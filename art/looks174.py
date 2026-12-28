"""26 Dec, 07:00: the Terror Officer's three men: one in the long black coat, two in the black parade tunic (tie, white belt, silver cords), all with a black armband with the SS runes in a double ring"""
import cv2,numpy as np,json; import looks173 as L3; from looks171 import Fi,save,soft,HAT,white_belt,black_closed; import figures as F_; from figures import front,circ
yy,xx=np.mgrid[:1024,:1024]; WHT=(196,202,204)
def runes(S=512):
    """badge as on the sleeve, seen the right way up"""
    k=np.zeros((S,S),np.float32); c=S/2
    for r,w in ((.465,.05),): cv2.circle(k,(int(c),int(c)),int(S*r),1.,max(2,int(S*w)),cv2.LINE_AA)
    for dx in(-.125,.125):   # one bolt: down, back up a little, down again
        P=np.array([(.060,-.250),(-.085,.055),(.000,.055),(-.090,.250),(.095,-.055),(.012,-.055),(.150,-.250)]); P=P*1.18+(dx-.02,0); cv2.fillPoly(k,[np.int32((P+.5)*S)],1.,cv2.LINE_AA)
    return k
def ss_band(t,disc,flipx):
    """the red band turns black, its sign becomes the runes. The arm lies on its side in the picture: up is to the left"""
    r=(t[...,2]>1.7*t[...,1])&(t[...,2]>50)&(yy>765)&(xx>690); m=cv2.morphologyEx(r.astype(np.uint8),cv2.MORPH_CLOSE,np.ones((61,61),np.uint8)); m=cv2.dilate(m,np.ones((5,5),np.uint8))>0
    n=cv2.GaussianBlur(np.random.RandomState(4).normal(0,1,(1024,1024)).astype(np.float32),(0,0),1); n/=n.std(); e=m&~(cv2.erode(m.astype(np.uint8),np.ones((1,9),np.uint8))>0); q=np.repeat((15+2*n)[...,None],3,2); q=np.where(e[...,None],np.array((70,71,72),np.float32),q); k=soft(m); t=t*(1-k)+q*k
    x0,x1,y0,y1=disc; cx,cy=(x0+x1)/2,(y0+y1)/2; w,h=(x1-x0)*1.30,(y1-y0)*1.32; b=runes(); b=np.rot90(b,1); b=b[::-1] if flipx else b; b=cv2.resize(b,(int(w),int(h)),interpolation=cv2.INTER_AREA); Y,X=int(cy-h/2),int(cx-w/2); a=np.zeros((1024,1024),np.float32); a[Y:Y+b.shape[0],X:X+b.shape[1]]=b; return t*(1-a[...,None])+np.array(WHT,np.float32)*a[...,None]
def parade():
    t=Fi('t143'); s=Fi('t18x'); r=((xx>=618)&(yy<792))|((xx>655)&(yy>=775))|((yy>838)&(xx<655)); t[r]=s[r]; f=front('officer',t)
    for sg in(-1,1):   # collar: runes on one side, four pips on the other
        q=[(sg*.047,1.690),(sg*.056,1.628),(sg*.106,1.619),(sg*.099,1.681)]; f.put(f.mask(q),(150,152,154)); c=np.mean(q,0); f.put(f.mask([tuple(c+(np.array(p)-c)*.88) for p in q]),(17,17,18))
        if sg==-1:
            for dx in(-.011,.011): P=np.array([(.007,.021),(-.007,-.003),(.001,-.003),(-.008,-.021),(.008,.003),(.001,.003),(.012,.021)]); f.put(f.mask([tuple(c+p+(dx,0)) for p in P]),(178,182,184))
        else:
            for dx in(-.010,.010):
                for dy in(-.011,.011): f.put(f.mask([tuple(c+(dx,dy)+np.array(p)*.0065) for p in((-1,0),(0,1),(1,0),(0,-1))]),(178,182,184))
    for x,y in((.011,1.478),(.011,1.385),(.011,1.288)): f.put(f.mask(circ(x,y,.0095)),(12,12,13)); f.put(f.mask(circ(x,y,.0080)),(140,145,148)); f.put(f.mask(circ(x-.002,y+.002,.0030)),(178,182,184))
    return f.back().astype(np.float32)
def black_band(t,disc):
    """black armband with the black swastika in its white disc"""
    global runes; x0,x1,y0,y1=disc; r_=runes; runes=lambda S=512:np.zeros((S,S),np.float32); o=ss_band(t,disc,True); runes=r_; R=((xx-(x0+x1)/2)/((x1-x0)/2+.5))**2+((yy-(y0+y1)/2)/((y1-y0)/2+.5))**2; d=soft(R<1.,.6)
    g=t.copy(); red=(t[...,2]>1.35*t[...,1])&(t[...,2]>45); g[red]=np.where((t[red].min(1)>70)[:,None],t[red].max(1)[:,None],(190,196,198)); return o*(1-d)+g*d
def sign():
    """the runes in the double ring, taken from the user's picture"""
    a=cv2.imread('/work/asset/src/ss_sign.png',-1).astype(np.float32); a=(a[...,:3].mean(2)*a[...,3]/255+255*(1-a[...,3]/255))/255 if a.shape[2]==4 else a.mean(2)/255; h,w=a.shape; Y,X=np.mgrid[:h,:w]; a[(X-w/2)**2+(Y-h/2)**2>(w*.436)**2]=0; c=int(w*.055); return cv2.resize(a[c:h-c,c:w-c],(512,512),interpolation=cv2.INTER_AREA)
def leather(t,m,seed=5):
    """black leather, 1.7.7: folds with a dark valley and a softly lit ridge, fine grain, worn edges on seams, collar and pockets; no painted streaks. GLOSS keeps what the light of the game needs"""
    rn=np.random.RandomState(seed); nz=lambda a:(a-a.mean())/a.std(); N=lambda sx,sy:nz(cv2.GaussianBlur(rn.normal(0,1,(1024,1024)).astype(np.float32),(0,0),sigmaX=sx,sigmaY=sy))
    wx,wy=N(20,20)*12,N(20,20)*12; w=lambda a:cv2.remap(a,(xx+wx).astype(np.float32),(yy+wy).astype(np.float32),cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT)
    ridge=lambda a,k:np.clip(1-np.abs(a)*k,0,1)
    h=ridge(w(N(38,13)),1.25)**1.7*np.clip(.6+.45*N(48,40),0,1.25)+.26*ridge(w(N(15,6)),1.6)**1.6*np.clip(.5+.5*N(30,30),0,1.2); h=cv2.GaussianBlur(h.astype(np.float32),(0,0),1.5)   # height of the folds
    lit=nz(cv2.GaussianBlur(h,(0,0),1.)-cv2.GaussianBlur(np.roll(h,4,0),(0,0),1.6)); val=np.clip(-nz(h-cv2.GaussianBlur(h,(0,0),9)),0,2)
    g=rn.normal(0,1,(1024,1024)).astype(np.float32); grain=nz(cv2.GaussianBlur(g,(0,0),.75)-cv2.GaussianBlur(g,(0,0),1.9)); crack=ridge(w(N(3.2,3.2)),3.2)**2   # pores and the net of tiny lines
    L=t.mean(2).astype(np.float32); hp=L-cv2.GaussianBlur(L,(0,0),5); ed=np.clip(cv2.GaussianBlur(np.abs(hp),(0,0),1.3)-3.,0,10)/10; wear=ed*np.clip(.55+.55*N(9,9),0,1.3)
    v=25+10*np.clip(lit,-1.5,2.6)+7*np.clip(h,0,1.4)-7*val+1.3*grain-2.2*crack+hp*1.0+24*wear; v=v.clip(6,100); k=soft(m,.8); K=k[...,0] if k.ndim==3 else k
    q=np.stack([v*.985+.5*(1-wear),v*.992,v*1.0+3.2*wear],2); sh=np.clip(.42+.34*h+.13*np.clip(lit,-1,2)-.2*val+.05*grain-.10*crack+.22*wear,.05,1.); GLOSS[:]=[K,sh]; return t*(1-k)+q*k
GLOSS=[]
def gloss():
    """what the game's light does with the jacket: strength and sharpness of the reflection, following the folds. Cloth stays dull"""
    k,sh=GLOSS; k=k.copy(); k[765:,774:842]=0   # the armband is cloth
    for x,a,lo,hi in(('spc',10,38,176),('gls',45,118,208)): cv2.imwrite('/work/asset/final_t160_%s.png'%x,np.repeat((a*(1-k)+(lo+(hi-lo)*sh)*k).clip(0,255).astype(np.uint8)[...,None],3,2))
def jacket():
    """leather tunic with cross strap, black belt, shirt and tie"""
    t=Fi('t18x'); p=Fi('t143'); sh=(F_.uvmask('officer',F_.V20)>.4); sh=cv2.dilate(sh.astype(np.uint8),np.ones((3,3),np.uint8))>0; k=soft(sh); t=t*(1-k)+p*k
    M=F_.body3d('officer'); Y3=np.nan_to_num(M[...,1],nan=-9.); up=(Y3>.86)&~((yy<412)&(xx<618))&~HAT; sat=t.max(2)-t.min(2); L=t.mean(2); keep=sh|(sat>26)|(L>78)|((yy>560)&(yy<607)&(xx<706))   # shirt, badges, buttons, belt
    f=front('officer',np.zeros((1024,1024,3),np.uint8)); [f.put(f.mask([(s*.040,1.700),(s*.050,1.612),(s*.116,1.605),(s*.112,1.695)]),(255,255,255)) for s in(-1,1)]; f.line([(-.118,1.735),(-.092,1.62),(-.030,1.45),(.055,1.22)],.030,(255,255,255)); keep|=f.back().mean(2)>90
    band=(xx>690)&(yy>765)&(t[...,2]>1.7*t[...,1])&(t[...,2]>50); keep|=band; keep=cv2.dilate(keep.astype(np.uint8),np.ones((3,3),np.uint8))>0; keep&=~((yy>765)&(xx>655)&~(cv2.dilate(band.astype(np.uint8),np.ones((9,9),np.uint8))>0)&(L<78)); return leather(t,up&~keep)
def run(fl=True):
    global runes
    save('t158',black_band(Fi('t23'),(789,835,860,905))); p=white_belt(parade()); b=black_closed(); q=(xx>655)&(yy>775); p[q]=b[q]; save('t159',p)
    r_=runes; runes=sign; j=ss_band(jacket(),(780,834,874,922),fl); runes=r_; save('t160',j); gloss()
    T=json.load(open('/tmp/designs.json')); T.update({'158':['c','t158'],'159':['o','t159'],'160':['o','t160']}); json.dump(T,open('/tmp/designs.json','w'))
if __name__=='__main__': L3.L2.L1.run(); L3.L2.run(); L3.run(); run()
