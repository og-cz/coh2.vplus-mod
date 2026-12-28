"""25 Dec, late: Goering red-brown boots and a clean armband, Goebbels gray armband with the symbol, Hitler belt and cross strap"""
import cv2,numpy as np,figures as F_
F=lambda n:cv2.imread('/work/asset/final_%s.png'%n).astype(np.float32); YY,XX=np.mgrid[:1024,:1024]
def save(n,t): cv2.imwrite('/work/asset/final_%s.png'%n,t.clip(0,255).astype(np.uint8))
def run():
    M=F_.body3d('officer'); X,Y,Z=[np.nan_to_num(M[...,i],nan=-9.) for i in range(3)]
    src=F('ss_white_tunic'); band=F_.band_(src)
    # Goering
    t=F('t141'); L=t.mean(2); side=np.sign(np.median(X[band&(Y>0)])); arm=(X*side>.17)&(Y>1.05)&(Y<1.66)
    dark=arm&(L<np.median(L[arm])*.62); dark=cv2.dilate(dark.astype(np.uint8),np.ones((5,5),np.uint8))>0; c=np.median(t[arm&~dark],0); g=1+np.random.RandomState(4).normal(0,.035,L.shape); f=np.where(cv2.GaussianBlur(dark.astype(np.float32),(0,0),1.2)[...,None]>.45,c*g[...,None],t); t=f
    k=cv2.GaussianBlur(band.astype(np.float32),(0,0),.8)[...,None]; t=t*(1-k)+src*k
    BT=((XX>788)&(YY>266)&(YY<530))|((XX>702)&(XX<930)&(YY>530)&(YY<792)); s=F('t48b'); b=s.mean(2); q=(b/np.median(b[BT])).clip(.45,2.2)[...,None]**.8; t=np.where((BT&(Y<.60))[...,None],np.array((19,25,48),np.float32)*q**.75,t); t=np.where((BT&(Y>.9))[...,None],np.array((80,75,66),np.float32)*g[...,None],t); save('t141',t)
    # Hitler: belt and strap of the marshal, darker
    m0=F('t141'); h=cv2.cvtColor(m0.astype(np.uint8),cv2.COLOR_BGR2HSV).astype(int); tor=(Y>.95)&(np.abs(X)<.24)&~BT
    lea=tor&((h[...,0]<12)|(h[...,0]>172))&(h[...,1]>95)&(YY>545)&(YY<900); buckle=(YY>556)&(YY<612)&(XX<706)&(m0.max(2)-m0.min(2)<14)&(m0.mean(2)>85); lea=cv2.morphologyEx((lea|buckle).astype(np.uint8),cv2.MORPH_CLOSE,np.ones((3,3),np.uint8)); n,lb,st,_=cv2.connectedComponentsWithStats(lea); lea=np.isin(lb,[i for i in range(1,n) if st[i,4]>250])
    t=F('t140'); k=cv2.GaussianBlur(lea.astype(np.float32),(0,0),.7)[...,None]; o=m0.copy(); lum=o.mean(2,keepdims=True); sat=(o.max(2)-o.min(2)>22)[...,None]; o=np.where(sat,o*np.array((1.05,1.30,1.45)),o); t=t*(1-k)+o*k; save('t140',t)
    # Goebbels
    s=F('t23'); r=F_.ARM(s)&(XX>760)&(YY>765); box=np.zeros_like(r); ys=np.where(r.any(1))[0]
    r=cv2.morphologyEx(r.astype(np.uint8),cv2.MORPH_CLOSE,np.ones((61,61),np.uint8))>0; t=F('t142'); red=F_.ARM(s); Ls=s.mean(2); v=np.where(red,s[...,2]*.62,Ls*np.where(Ls>70,.95,1.)); o=np.repeat(v[...,None],3,2)*np.array((1.,.99,.97)); k=cv2.GaussianBlur(r.astype(np.float32),(0,0),.7)[...,None]; save('t142',t*(1-k)+o*k)
if __name__=='__main__': run()
