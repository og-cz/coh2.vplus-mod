"""1.8.4: panzergrau for OKW, dunkelgelb for Ostheer, several kinds of each. Only paint changes colour: rubber, tracks, rust, wood and dark holes stay."""
import sys,os,ctypes,cv2,numpy as np; sys.path[:0]=['/work','/work/asset']; import rgt,tex
_l=ctypes.CDLL('/work/asset/bc1.so')
def bc1(img):
    im=np.ascontiguousarray(img[...,:3],np.uint8); h,w=im.shape[:2]; o=np.zeros(h*w//2,np.uint8); _l.bc1(im.ctypes.data_as(ctypes.c_void_p),w,h,o.ctypes.data_as(ctypes.c_void_p)); return o.tobytes()
tex.bc1=bc1
#            RGB of clean paint, contrast, black creases, metal chips, dirt (strength, RGB), cloudiness
V={'blue': ((73,82,91),1.05,.35,.55,(.16,(74,64,50)),.10),   # bluish grey, metallic
   'light':((95,100,103),.95,.25,.25,(.20,(86,76,62)),.08),   # light grey paint
   'grey': ((80,84,86),1.0,.35,.35,(.18,(78,68,54)),.10),     # plain grey metal
   'black':((49,53,57),1.0,.30,.50,(.20,(66,57,46)),.10),      # dark black-grey
   'desert':((134,112,74),1.0,.45,.12,(.20,(92,70,46)),.09),   # desert yellow
   'lbrown':((118,97,68),1.0,.50,.15,(.22,(74,55,38)),.10),    # light brown
   'dbrown':((90,72,46),1.05,.70,.22,(.25,(52,40,28)),.14),    # darker brown, black creases
   'metal':((101,85,58),1.10,.60,.60,(.34,(66,50,34)),.16),    # dirty metallic brown
   'kub':  ((41,44,48),1.0,.25,.35,(.16,(62,54,44)),.08),'kubw':((47,46,43),1.0,.25,.30,(.24,(74,61,45)),.08)}
Yc=np.float32([.299,.587,.114]); ss=lambda x,a,b:np.clip((x-a)/(b-a),0,1)**2*(3-2*np.clip((x-a)/(b-a),0,1))
def noise(H,W,s,seed):
    r=np.random.RandomState(seed); k=max(1,int(s//3)); n=cv2.GaussianBlur(r.normal(0,1,(H//k+2,W//k+2)).astype(np.float32),(0,0),s/k); n=cv2.resize(n,(W,H),interpolation=cv2.INTER_CUBIC); return n/n.std()
def paint(im,kind,seed=1,keep=None,only=None):
    """im BGR; keep = mask that stays; only: 'blue' = paint is the bluish part, 'green' = the green part"""
    T,con,crease,chip,(ds,dc),cl=V[kind]; f=im[...,:3].astype(np.float32)[...,::-1]; H,W=f.shape[:2]; u=W/2048
    Y=f@Yc; s=cv2.GaussianBlur(f,(0,0),2.2*u+.6); Ys=s@Yc+1e-3; r,g,b=(s[...,i]/Ys for i in range(3)); sat=np.maximum(np.maximum(r,g),b)-np.minimum(np.minimum(r,g),b)
    wt=ss(Ys,14,34)
    rust=ss(r-b,.62,.86)*ss(r-g,.22,.36); wt=wt*(1-.75*rust)                       # rust and brown wood
    if only=='green': wt=wt*np.maximum(ss(g-r,-.10,-.02),ss(g-b,.10,.2)*.0)
    elif only=='blue': wt=wt*ss(b-r,-.02,.08)
    else: wt=wt*(1-ss(g-r,.10,.25))                                                 # green canvas etc.
    if keep is not None: wt[keep]=0
    m=(wt>.7)&(Ys>30); base=np.percentile(Ys[m],70) if m.sum()>2000 else 80.
    q=cv2.resize(Y,(W//8,H//8),interpolation=cv2.INTER_AREA); mm=cv2.resize(m.astype(np.float32),(W//8,H//8),interpolation=cv2.INTER_AREA); k=(0,0); lo=cv2.GaussianBlur(q*mm,k,26*u)/(cv2.GaussianBlur(mm,k,26*u)+.02); lo=cv2.resize(np.where(lo<20,base,lo),(W,H)); 
    loc=base*(np.clip(lo/base,.35,1.6)**.45)                                        # parts painted darker or lighter on the sheet come closer together
    tone=np.clip(Y/loc,0,2.2); tone=np.where(tone>1,1+(tone-1)*.75,tone)
    hp=(Y-cv2.GaussianBlur(Y,(0,0),7*u))/base
    tone=1+(tone-1)*con; tone-=crease*np.clip(-hp-.03,0,.5)*1.6; edge=np.clip(hp-.10,0,.6)
    c=1+cl*.5*noise(H,W,90*u,seed)+.030*noise(H,W,3*u+.5,seed+1); n=noise(H,W,34*u,seed+2)+.6*noise(H,W,9*u,seed+3); d=ds*ss(n,.0,2.2)+ds*.9*ss(1-tone,.12,.6)
    out=np.float32(T)*np.clip(tone*c,0.03,2.2)[...,None]; DC=np.float32(dc)*np.clip(tone,.05,1.4)[...,None]; out=out*(1-d[...,None])+DC*d[...,None]
    fl=ss(noise(H,W,2.4*u+.5,seed+4)+.5*noise(H,W,14*u,seed+5),2.35,2.9)*chip; met=np.float32([128,128,124] if T[2]>=T[0]*.95 else [62,54,44]); a=np.clip(edge*1.5*chip+fl*.8,0,.75)*(tone>.45); out=out*(1-a[...,None])+met*np.clip(tone,.3,1.3)[...,None]*a[...,None]
    white=ss(Y,1.9*base,2.4*base)*ss(.22-sat,0,.1)*(only is None); wt=np.clip(wt*(1-white),0,1); wt=cv2.GaussianBlur(wt,(0,0),.8)
    return np.clip(f*(1-wt[...,None])+out*wt[...,None],0,255).astype(np.uint8)[...,::-1]
def load(p): return rgt.decode(*max(rgt.mips(p)[0],key=lambda x:x[0]))[0][...,:3]
if __name__=='__main__':
    import time; A='/tmp/src184/art/armies/'; L=[]
    for p,ks in (('german/vehicles/tiger/tiger','dbrown grey'),('west_german/vehicles/panther_ausf_g/panther','desert blue'),('german/vehicles/stug_iii/stug_iii','metal black'),('german/vehicles/halftrack/halftrack','lbrown light'),('west_german/vehicles/kubelwagen/kubelwagen','kub kubw'),('soviet/weapons/antitank_45mm_m1942/antitank_45mm_m1942','desert blue')):
        i=load(A+p+'_dif.rgt'); t=time.time(); o=[paint(i,k,3,None,'green' if '45mm' in p else None) for k in ks.split()]; print(p,i.shape,time.time()-t); L.append(np.hstack([cv2.resize(x,(640,640),interpolation=cv2.INTER_AREA) for x in [i]+o]))
    cv2.imwrite('/tmp/p184/t.jpg',np.vstack([np.hstack(L[k:k+2]) for k in (0,2,4)]),[1,85])
