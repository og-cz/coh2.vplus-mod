"""rolled-up sleeves: forearm vertices slimmer (same mesh), skin and rolled cuff painted on the forearm"""
from meshes import *; import cv2
A=np.array([.24,1.50,0.]);Z=np.array([.56,1.14,.05]); D_=(Z-A)/np.linalg.norm(Z-A); LEN=np.linalg.norm(Z-A)
def arm(P):
    q=P.copy(); q[:,0]=np.abs(q[:,0]); t=((q-A)@D_)/LEN; c=A+t[:,None]*LEN*D_; return t,q-c,((q[:,0]>.2)&(q[:,1]>.95)&(np.linalg.norm(q-c,axis=1)<.14))
T0,T1=.52,.64
def axis_fix(r):
    P=r.pos(); t,d,on=arm(P); return P,t,d,on
def mesh(b):
    r=Rgm(b); P,t,d,on=axis_fix(r); s=np.sign(P[:,0])
    # centre of the sleeve at each t, taken from the sleeve itself
    k=on&(t>.6); cen=np.zeros((len(P),3)); 
    for i in np.where(on&(t>.45))[0]:
        w=np.exp(-((t-t[i])/.09)**2)*on*(s==s[i]); cen[i]=(d*w[:,None]).sum(0)/w.sum()
    rr=np.linalg.norm(d-cen,axis=1); tgt=np.interp(t,[.60,.68,1.05],[1.,.047,.029]); 
    for i in np.where(k)[0]:
        R_=rr[i]; new=min(R_,tgt[i]) if t[i]>.66 else R_*1.04; v=cen[i]+(d[i]-cen[i])*new/max(R_,1e-6); c=A+t[i]*LEN*D_; p=c+v; p[0]*=s[i]; r.setpos(np.array([i]),p)
    return r.out(),k.sum()
def paint(src,out):
    r=Rgm(rd(F_OFF)); P,t,d,on=axis_fix(r); uv=r.uv()*1024; im=cv2.imread('final_%s.png'%src).astype(np.float32); M_=np.full((1024,1024),-1.,np.float32)
    for g in ('lod0_body','lod1_body','lod2_body')[:1]:
        for f in r.tri(g):
            if not on[f].all() or t[f].max()<.45: continue
            q=uv[f]; x0,y0=np.floor(q.min(0)).astype(int)-1; x1,y1=np.ceil(q.max(0)).astype(int)+2; x0,y0=max(x0,0),max(y0,0); gx,gy=np.meshgrid(np.arange(x0,min(x1,1024)),np.arange(y0,min(y1,1024))); a,b,c=q; den=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
            if abs(den)<1e-6: continue
            w0=((b[1]-c[1])*(gx-c[0])+(c[0]-b[0])*(gy-c[1]))/den; w1=((c[1]-a[1])*(gx-c[0])+(a[0]-c[0])*(gy-c[1]))/den; w2=1-w0-w1; k=np.minimum(np.minimum(w0,w1),w2)>-.04; M_[gy[k],gx[k]]=(w0*t[f[0]]+w1*t[f[1]]+w2*t[f[2]])[k]
    L=im.mean(2); cuff=(M_>=T0)&(M_<T1); skin=M_>=T1; ref=np.median(im[(M_>.45)&(M_<T0)],0) if ((M_>.45)&(M_<T0)).any() else np.median(im[cuff],0); print(src,'cuff',cuff.sum(),'skin',skin.sum(),ref)
    rn=cv2.GaussianBlur(np.random.RandomState(3).normal(0,1,(1024,1024)).astype(np.float32),(0,0),3)*10; SK=np.array((88,112,150),np.float32); s=(1+rn/100*3)[...,None]
    shade=np.interp(M_,[T1,T1+.05,1.05],[.55,.95,1.])[...,None]; im[skin]=(SK*s*shade)[skin]
    u=(M_-T0)/(T1-T0); fold=(1.25+.22*np.sin(u*np.pi*4))*np.where((u<.07)|(u>.93)|(np.abs(u-.5)<.045),.45,1); im[cuff]=(ref*fold[...,None]*s)[cuff]; cv2.imwrite('final_%s.png'%out,im.clip(0,255).astype(np.uint8))
def run():
    for a,b in (('t69','t108'),('t70','t109'),('t75','t110')): paint(a,b)
if __name__=='__main__': print(mesh(officer(False,False))[1]); run()
