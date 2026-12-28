import cv2,numpy as np,sys; from rgmio import *
r=Rgm(open('src/off/ArtHigh/officer.rgm','rb').read()); uv=r.uv()*1024
def mask(groups):
    m=np.zeros((1024,1024),np.uint8)
    for g in r.g:
        if any(w in g[0] for w in groups):
            for t in r.tri(g[0]): cv2.fillConvexPoly(m,np.round(uv[t]).astype(np.int32),1)
    return cv2.dilate(m,np.ones((5,5),np.uint8))>0
h=mask(['hat'])&~mask(['body','accessory']); t=cv2.imread('final_t49w.png'); g=cv2.imread('final_heer_general.png'); print('hat px',h.sum(),'changed',(np.abs(t.astype(int)-g)[h].max(1)>8).sum()); t[h]=g[h]; cv2.imwrite('final_t49w.png',t)
for n in ('t100n','t102n','t98n','t97n'):
    a=cv2.imread('final_%s.png'%n).astype(np.float32); L=a.mean(2); hsv=cv2.cvtColor(a.astype(np.uint8),cv2.COLOR_BGR2HSV); 
    print(n,'median',np.median(a.reshape(-1,3),0))
c=np.hstack([cv2.resize(cv2.imread('final_%s.png'%n),(700,700)) for n in ('t100n','t102n','t98n')]); cv2.imwrite('/tmp/c.png',c)
# flat brown strip by the buckle of 49/100
t=cv2.imread('final_t49w.png'); m=np.zeros((1024,1024),np.uint8); q=np.s_[530:640,165:195]; m[q]=(np.abs(t[q].astype(int)-(20,42,66)).max(2)<6); m=cv2.dilate(m,np.ones((3,3),np.uint8)); k=m[568:597,170:190]*0; belt=np.zeros_like(m); belt[566:586,165:172]=1; m[belt>0]=0; t=cv2.inpaint(t,m,3,cv2.INPAINT_TELEA); cv2.imwrite('final_t49w.png',t)
# black specks above the tie of the SA general
t=cv2.imread('final_t14.png'); m=np.zeros((1024,1024),np.uint8); q=np.s_[600:656,185:225]; m[q]=(t[q].max(2)<45); m=cv2.dilate(m,np.ones((3,3),np.uint8)); m[657:]=0; t=cv2.inpaint(t,m,4,cv2.INPAINT_TELEA); cv2.imwrite('final_t14.png',t)
