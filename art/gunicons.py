import sys; sys.path.insert(0,'/work/asset'); import numpy as np,cv2,glob
from rgmio import Rgm; import dual as D
OUT='/work/coh2.vplus-mod/tools/uniform_icons/'
def side(src,L,W):
    """the game's own gun model from the side: light gray steel, dark outline"""
    b=open(src+'rgm','rb').read(); r=Rgm(b); P=r.pos().astype(float); G=[g[0] for g in r.g]; print(src[-20:],G,P.min(0).round(2),P.max(0).round(2))
    use=[g for g in G if 'lod0' in g] or [g for g in G if not any(x in g for x in('lod1','lod2','lod3','clip_reload','flash'))] ; T=np.vstack([r.tri(g) for g in use]); T=T[(T[:,0]!=T[:,1])&(T[:,1]!=T[:,2])&(T[:,0]!=T[:,2])]
    v=np.unique(T); q=P[v]; ax=np.argsort(np.ptp(q,axis=0))[::-1]; return P,T,ax
def draw(P,T,a,b,c,sa,sb,S=1000,w=900):
    v=np.unique(T); q=P[v]; k=w/np.ptp(q[:,a]); X=(P[:,a]-q[:,a].mean()*0-(q[:,a].min()+q[:,a].max())/2)*sa*k+S/2; Y=S/2-(P[:,b]-(q[:,b].min()+q[:,b].max())/2)*sb*k
    img=np.zeros((S,S),np.float32); m=np.zeros((S,S),np.uint8); n=np.cross(P[T[:,1]]-P[T[:,0]],P[T[:,2]]-P[T[:,0]]); n/=np.linalg.norm(n,axis=1,keepdims=True)+1e-12; o=np.argsort(P[T].mean(1)[:,c]); 
    for t in o:
        if n[t,c]<0: continue
        l=.50+.36*max(0,n[t,b]*sb)+.22*n[t,c]; pts=np.int32(np.stack([X[T[t]],Y[T[t]]],1)*16); cv2.fillConvexPoly(img,pts,float(l),cv2.LINE_8,4); cv2.fillConvexPoly(m,pts,255,cv2.LINE_8,4)
    return img,m
def gun_(k):
    P,T,ax=side(D.GUN[k][0],0,0); i,m=draw(P,T,ax[0],ax[1],ax[2],1,1,S=1400,w=1300)
    y,x=np.where(m>0); s=slice(y.min(),y.max()+1),slice(x.min(),x.max()+1); i,m=i[s],m[s]; e=cv2.erode(m,np.ones((15,15)))>0
    c=np.repeat((i*255/ .86)[...,None],3,2).clip(0,255); return c,m.astype(np.float32)/255
def place(o,a,g,cx,cy,w,ang=0.):
    """o: 512 canvas colour, a: alpha"""
    c,m=g; k=w/m.shape[1]; M=cv2.getRotationMatrix2D((m.shape[1]/2,m.shape[0]/2),ang,k); M[:,2]+=np.array((cx,cy))-np.array((m.shape[1]/2,m.shape[0]/2)); c2=cv2.warpAffine(c.astype(np.float32),M,(512,512),flags=cv2.INTER_AREA); m2=cv2.warpAffine(m,M,(512,512),flags=cv2.INTER_AREA)
    sh=cv2.dilate((m2>.5).astype(np.float32),cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(21,21))); a[:]=np.maximum(a,sh); o[:]=o*(1-sh[...,None])+np.array((16,18,18))*sh[...,None]; o[:]=o*(1-m2[...,None])+c2*np.array((.94,1.,1.))*(m2[...,None]>0)*1.0*np.minimum(1,m2[...,None])/np.maximum(m2[...,None],1e-3)*m2[...,None]
def make(k,n):
    g=GN[k]; o=np.zeros((512,512,3),np.float32); a=np.zeros((512,512),np.float32)
    if k=='luger':
        if n==1: place(o,a,g,256,256,400)
        else: place(o,a,g,166,170,300); place(o,a,g,344,342,300)
    elif n==1: place(o,a,g,256,256,488,14)
    else: place(o,a,g,256,140 if k=='mp40' else 134,488); place(o,a,g,256,372 if k=='mp40' else 372,488)
    A=cv2.resize(a,(64,64),interpolation=cv2.INTER_AREA); C=cv2.resize(o*a[...,None],(64,64),interpolation=cv2.INTER_AREA)/np.maximum(A,1e-3)[...,None]; return np.dstack([C,A*255]).clip(0,255).astype(np.uint8)
GN={k:gun_(k) for k in('mp40','stg','luger')}; r=[]
for k,n in(('mp40',1),('mp40',2),('stg',1),('stg',2),('luger',2)):
    i=make(k,n); cv2.imwrite(OUT+'g_%s_%d.png'%(k,n),i); al=i[...,3:]/255.; v=(i[...,:3]*al+np.array((58,62,60))*(1-al)).astype(np.uint8); r.append(cv2.copyMakeBorder(v,4,4,4,4,cv2.BORDER_CONSTANT,value=(20,20,20)))
s=np.hstack(r); cv2.imwrite('/tmp/gg.png',np.vstack([cv2.resize(s,None,fx=4,fy=4,interpolation=cv2.INTER_CUBIC),cv2.copyMakeBorder(s,0,0,0,s.shape[1]*3,cv2.BORDER_CONSTANT)]))
