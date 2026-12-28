"""texture and shape variants: camouflage jackets and trousers, the machine gunner's coat, slimmer trousers, balaclava, hair"""
import cv2,numpy as np; from gear import *; import anym,glob
f_=lambda n:cv2.imread('final_%s.png'%n).astype(np.float32); sv=lambda n,t:cv2.imwrite('final_%s.png'%n,t.clip(0,255).astype(np.uint8)); YY,XX=np.mgrid[:1024,:1024]
def camo(src,out,where,kind,seed,sc=1.):
    """only the cloth: straps, pouches, collar patches and buttons stay"""
    t=f_(src); h=cv2.cvtColor(t.astype(np.uint8),cv2.COLOR_BGR2HSV).astype(int); L=t.mean(2); rg=np.random.RandomState(seed); C=splinter(1024,1024,sc,rg) if kind=='splinter' else oak(1024,1024,sc,rg,kind=='oak')
    if where=='legs': m=(YY<412)&(XX<618)
    else: m=((YY>=412)|(XX>=618))&(h[...,0]>38)&(h[...,0]<100)&(h[...,1]>22)
    m=cv2.morphologyEx(m.astype(np.uint8),cv2.MORPH_OPEN,np.ones((3,3),np.uint8)); g=(L/np.median(L[m>0])).clip(.45,1.55)[...,None]; k=cv2.GaussianBlur(m.astype(np.float32),(0,0),.8)[...,None]; sv(out,t*(1-k)+C*g**.8*(.60 if kind=='splinter' else .72)*k)
def slim(b,k=.80,z=.93):
    """breeches cut closer"""
    r=Rgm(b); P=r.pos(); v=np.where((P[:,1]>.45)&(P[:,1]<.97)&(np.abs(P[:,0])<.33))[0]; w=np.interp(P[v,1],[.45,.60,.86,.97],[0,1,1,0]); s=np.sign(P[v,0]); c=s*np.interp(P[v,1],[.45,.97],[.125,.10]); q=P[v].copy(); o=s*(q[:,0]-c)>0; q[:,0]=np.where(o,c+(q[:,0]-c)*(1-(1-k)*w),q[:,0]); zc=.0; q[:,2]=zc+(q[:,2]-zc)*(1-(1-z)*w); r.setpos(v,q); return r.out()
HEADF=glob.glob('/tmp/bh/**/basehead.rgm',recursive=True)[0]; HK={'01':8,'07':2,'09':3,'10':14,'11':4,'12':9,'13':0}
def balaclava():
    """knitted hood: the head's own shape, slightly bigger, open at the face"""
    r=Rgm(open(HEADF,'rb').read(),9); P=r.pos(); N=r.nrm(); T=r.tri('GEO_base_head_12'); N/=np.linalg.norm(N,axis=1)[:,None]+1e-9
    q=P+N*.0065; low=np.interp(P[:,1],[1.66,1.72],[1,0])[:,None]; c=np.array([0,0,.035]); q=q+(q-c)*np.array([.22,0,.20])*low; q[:,0]=np.clip(q[:,0],-.093,.093)
    ct=P[T].mean(1); face=(ct[:,2]>.055)&((ct[:,0]/.056)**2+((ct[:,1]-1.80)/.066)**2<1); inner=(np.linalg.norm(ct*np.array([1,0,1])-np.array([0,0,.05]),axis=1)<.035)&(ct[:,1]<1.86); T=T[~(face|inner)]; use=np.unique(T); m={int(a):i for i,a in enumerate(use)}; T=np.vectorize(m.get)(T); Q=q[use]
    fn=np.cross(Q[T[:,1]]-Q[T[:,0]],Q[T[:,2]]-Q[T[:,0]]); w=((Q[T].mean(1)-np.array([0,1.80,.04]))*fn).sum(1)<0; T[w]=T[w][:,::-1]
    hat=np.unique(HB.tri('hat')); hv=hat[np.argmax(HB.V[hat][:,16:20][:,2])]; own=np.array([hv if y>1.705 else HI[np.argmin(np.linalg.norm(HP[HI]-p,axis=1))] for p,y in zip(Q,P[use][:,1])])
    u,v,k=cu('wool'); an=np.arctan2(Q[:,0],Q[:,2]-.03)/np.pi*.5+.5; U=np.stack([u+k*an,v+k*np.clip((Q[:,1]-1.62)/.34,0,1)],1); return Q,U,T,own
def balaclava_rgm(): P,U,T,o=balaclava(); return write(P,U,T,None,o)
# hair -----------------------------------------------------------------
HAIR={'blond':(76,106,126),'light':(94,126,146),'gold':(50,78,102),'brown':(28,46,64),'dark':(19,22,26)}
def headtex(n,c):
    t=anym.tex(glob.glob('/tmp/bh/**/base_head_%s_dif.rgt'%n,recursive=True)[0])[...,:3].astype(np.float32); H,W=t.shape[:2]; y,x=np.mgrid[:H,:W]; x=x/W; y=y/H; L=t.mean(2); Ls=cv2.GaussianBlur(L,(0,0),2)
    if n=='13':
        sat=t.max(2)-t.min(2); m=(y>.24)&(x<.91)&(cv2.GaussianBlur(sat,(0,0),2)<np.where(L>90,40,20))&~(((x-.45)/.17)**2+((y-.50)/.30)**2<1)&~((y>.84)&(x>.31)&(x<.59))
    else:
        th={'01':92,'12':86,'11':60,'09':64,'07':62,'10':60}[n]; cx=.435; face=(((x-cx)/.150)**2+((y-.47)/.245)**2<1)|((np.abs(x-cx)<.235)&(y<.40)) if n not in('01','12') else ((x-cx)/.165)**2+((y-.50)/.30)**2<1; m=(Ls<th)&(y>.27)&(x<.86)&~face&~((y>.855)&(x>.31)&(x<.56))
        ear=(((x-.23)**2/.045**2+(y-.45)**2/.13**2)<1)|(((x-.635)**2/.045**2+(y-.45)**2/.13**2)<1); m&=~(ear&(L>th*.75))
    m=cv2.morphologyEx(m.astype(np.uint8),cv2.MORPH_CLOSE,np.ones((5,5),np.uint8)); m=cv2.morphologyEx(m,cv2.MORPH_OPEN,np.ones((3,3),np.uint8)); k=cv2.GaussianBlur(m.astype(np.float32),(0,0),2.2)[...,None]; ref=np.median(L[m>0]); g=(L/ref).clip(.45,2.)**.8; o=t*(1-k)+g[...,None]*np.array(HAIR[c],np.float32)*k; return o.clip(0,255).astype(np.uint8)
from haircut import headtex   # shaved sides, combed top (25 Dec)
SETS={'a':{'01':'blond','07':'gold','09':'blond','10':'light','11':'gold','12':'brown','13':'dark'},'b':{'01':'blond','07':'light','09':'gold','10':'blond','11':'light','12':'gold','13':'blond'}}
def coatstraps(src,out,col,strap):
    """dark field coat with rifle straps and cartridge pouches (his reference picture)"""
    t=f_(src); h=cv2.cvtColor(t.astype(np.uint8),cv2.COLOR_BGR2HSV).astype(int); L=t.mean(2); m=(YY<905)&(h[...,0]>30)&(h[...,0]<110)&~((YY>455)&(YY<492)&(XX<770))&(h[...,1]>8); m=cv2.morphologyEx(m.astype(np.uint8),cv2.MORPH_OPEN,np.ones((3,3),np.uint8)); k=cv2.GaussianBlur(m.astype(np.float32),(0,0),.8)[...,None]; g=(L/np.median(L[m>0])).clip(.35,1.9)[...,None]; t=t*(1-k)+np.array(col,np.float32)*g*k; sv(out,t)
    import runpy; ns={}; s_=open('troop.py').read(); exec(s_[:s_.index('BR=(19')],ns); use,Front,G,leather,rect,flip,F=[ns[q] for q in ('use','Front','G','leather','rect','flip','F')]
    use('coat'); gk=[x for x in ns['G'] if 'lod0_body' in x][0]; f=Front(F(out),ns['G'][gk],-.26,.26,1.08,1.76,1700); c=np.array(strap,float)*1.15
    for sx in(-1,1):
        leather(f,[(sx*.108,1.72),(sx*.103,1.62),(sx*.092,1.44),(sx*.084,1.265)],.024,strap); rect(f,sx*.097-.015,1.50,sx*.097+.015,1.526,(112,116,118))
        for i in range(3):
            x=sx*(.074+.040*i); a,b=x-.018,x+.018; rect(f,a-.003,1.140,b+.003,1.268,(8,9,8)); rect(f,a,1.143,b,1.265,c); rect(f,a,1.198,b,1.265,c*1.35+3); rect(f,a,1.195,b,1.200,(8,8,8)); rect(f,x-.0032,1.18,x+.0032,1.187,(128,132,134))
    cv2.imwrite('final_%s.png'%out,f.back()); flip(); f=Front(F(out),ns['G'][gk],-.26,.26,1.08,1.76,1700)
    for sx in(-1,1): leather(f,[(sx*.100,1.72),(sx*.078,1.62),(sx*.006,1.50)],.024,strap)
    leather(f,[(0,1.50),(0,1.255)],.022,strap); cv2.imwrite('final_%s.png'%out,f.back()); flip()
def helmcamo(src,out,kind):
    t=f_(src); rg=np.random.RandomState(11); C=(splinter if kind=='splinter' else oak)(1024,1024,1.1,rg); L=t.mean(2); sv(out,C*.62*(L/np.median(L)).clip(.6,1.4)[...,None])
def run():
    import sleeves
    for a,b in(('t64','t111'),('t66','t112'),('t72','t119'),('t70','t109')): sleeves.paint(a,b)
    camo('t68','t113','tunic','splinter',21); camo('t67','t114','tunic','splinter',35); camo('t76','t116','tunic','oak',4); camo('t77','t117','legs','oak',9); camo('t71','t118','legs','pea',12); camo('t69','t120','tunic','oak',17); camo('t75','t121','tunic','splinter',52,1.15)
    coatstraps('c_army_soldier_coat','t122',(40,47,40),(19,19,21)); coatstraps('t62','t123',(24,33,24),(19,19,21))
    sleeves.paint('t1','t125'); t=f_('t19x'); m=(YY<412)&(XX<618); L=t.mean(2); t[m]=(np.array((40,41,42),np.float32)*(L/np.median(L[m]))[...,None].clip(.3,2.2))[m]; sv('t126',t); helmcamo('helm_army','helm_splinter','splinter'); helmcamo('helm_ss','helm_oak','oak')
if __name__=='__main__':
    run(); P,U,T,o=balaclava(); print('hood',len(P),len(T)); balaclava_rgm()
    r=[np.hstack([cv2.resize(headtex(n,c),(380,300)) for n,c in d.items()]) for d in SETS.values()]; cv2.imwrite('/tmp/c.png',np.vstack(r))
