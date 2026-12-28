import numpy as np,cv2
def kepi(top,side,cord,band,cx=0.,cz=.012,y0=1.868,eagle_=None):
    """round SA cap: band, crown a little wider, flat top, black peak. (pos, uv, tris, texture)"""
    N=40; P=[];U=[];T=[]; a=np.linspace(0,2*np.pi,N+1)
    ring=[(y0,.089,.112,0.0),(y0+.036,.0905,.1135,.25),(y0+.040,.0915,.1145,.28),(y0+.088,.0935,.1165,.66),(y0+.092,.091,.114,.69),(y0+.089,.080,.102,.76),(y0+.089,.001,.001,.98)]
    for y,rx,rz,v in ring:
        for w in a:
            dy=-.012*max(0,np.cos(w))*(y-y0)/.09; P.append((cx+rx*np.sin(w),y+dy,cz+rz*np.cos(w))); U.append(((w/(2*np.pi)+.5)%1 if 0<w<2*np.pi else .5,v))
    # keep the seam at the back: front (w=0) is u=.5
    U=[(((k%(N+1))/N),v) for k,(u,v) in enumerate(U)]
    for r in range(len(ring)-1):
        for i in range(N):
            q=r*(N+1)+i; T+=[[q,q+1,q+N+2],[q,q+N+2,q+N+1]]
    b=len(P); M=16
    for k,(e,dy) in enumerate(((0,.006),(.030,-.004),(.052,-.018))):
        for i in range(M+1):
            w=(i/M-.5)*2.1; s=np.cos(w/2.1*np.pi)**.6 if abs(w)<1.05 else 0; P.append((cx+(.089+e*s*.55)*np.sin(w),y0+dy*s,cz+(.112+e*s)*np.cos(w))); U.append((.02+.9*i/M,.990+.004*k))
    for k in range(2):
        for i in range(M): q=b+k*(M+1)+i; T+=[[q,q+1,q+M+2],[q,q+M+2,q+M+1]]
    n=len(T); T+= [t[::-1] for t in T[-2*2*M:]]
    H,W=512,1024; im=np.zeros((H,W,3),np.float32); rn=np.random.RandomState(1).normal(0,1,(H,W)); rn=cv2.GaussianBlur(rn,(0,0),1.2)*3; yy=np.arange(H)/H
    im[yy<.27]=band; im[(yy>=.27)&(yy<.70)]=side; im[(yy>=.70)&(yy<.985)]=top; im[yy>=.985]=(14,14,15); 
    im+=rn[...,None]; im[yy>=.985]=(14,14,15)
    for v in (.27,.675): cv2.line(im,(0,int(v*H)),(W,int(v*H)),cord,6,cv2.LINE_AA)
    # chin cord and buttons on the front (front is u=0 and u=1): draw rolled
    im=np.roll(im,W//2,1); f=W//2; cv2.ellipse(im,(f,int(.03*H)),(230,34),0,0,180,tuple(float(x)*.55 for x in cord),16,cv2.LINE_AA); cv2.ellipse(im,(f,int(.03*H)),(230,34),0,0,180,cord,8,cv2.LINE_AA)
    for s in (-230,230): cv2.circle(im,(f+s,int(.05*H)),13,cord,-1,cv2.LINE_AA)
    cv2.circle(im,(f,int(.40*H)),13,cord,-1,cv2.LINE_AA)
    if eagle_ is not None:
        I,A=eagle_; w=150; h=int(.17*H); I=cv2.resize(I,(w,h),interpolation=cv2.INTER_AREA)[::-1]; A=cv2.resize(A,(w,h),interpolation=cv2.INTER_AREA)[::-1][...,None]; y=int(.47*H); R=im[y:y+h,f-w//2:f+w//2]; im[y:y+h,f-w//2:f+w//2]=R*(1-A)+I*A
    im=np.roll(im,-(W//2),1); return np.array(P,np.float32),np.array(U,float),np.array(T),im.clip(0,255).astype(np.uint8)
