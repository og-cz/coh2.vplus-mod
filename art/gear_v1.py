"""small gear as extra parts (same way as the helmets): bread bag, canteen, gas mask tin, blanket roll, pack, map case, binoculars, pouches, balaclava"""
from meshes import *; import cv2
O_=Rgm(rd(F_OFF)); OP=O_.pos(); OT=np.vstack([O_.tri('lod0_body')])
HB=Rgm(rd(F_HMG)); HP=HB.pos(); HI=np.unique(HB.tri('body'))
def out(x,y,front=True):
    """z of the uniform's surface at x,y"""
    t=OP[OT]; c=t.mean(1); k=(np.abs(c[:,1]-y)<.09)&(np.abs(c[:,0]-x)<.09); v=np.unique(OT[k]); q=OP[v]; w=np.exp(-((q[:,0]-x)**2+(q[:,1]-y)**2)/.03**2); z=q[:,2]
    return float(max(z[w>.12*w.max()]) if front else min(z[w>.12*w.max()]))
CELL={'canvas':0,'felt':1,'tin':2,'black':3,'brown':4,'camo':5,'mp':6,'stg':7,'wool':8,'lens':9,'mess':10,'wood':11,'steel':12,'oak':13,'strap':14,'bcase':15}
def cu(name): i=CELL[name]; return (i%4)*.25+.006,(i//4)*.25+.006,.238
class Kit:
    def __init__(s): s.P=[];s.U=[];s.T=[];s.B=[];s.n=0
    def add(s,P,U,T,at): P=np.asarray(P,float); T=np.asarray(T,int); s.P.append(P); s.U.append(np.asarray(U,float)); s.T.append(np.asarray(T,int)+s.n); s.B+= [at]*len(P); s.n+=len(P)
    def quad(s,c,mat,at,flip=False):
        u,v,k=cu(mat); uv=[(u,v+k),(u+k,v+k),(u+k,v),(u,v)]; s.add(c,uv,[(0,1,2),(0,2,3)],at)
    def box(s,c,size,mat,at,yaw=0.,roll=0.,pitch=0.,bev=.12,side=None):
        """rounded front: a box whose outer face is a little smaller. local z points outward"""
        i0=len(s.P); w,h,d=np.array(size)/2; R=rot(yaw,pitch,roll); c=np.array(c,float); b=1-bev; f=lambda x,y,z:c+R@np.array([x,y,z])
        A_=[f(-w*b,-h*b,d),f(w*b,-h*b,d),f(w*b,h*b,d),f(-w*b,h*b,d)]; B_=[f(-w,-h,-d),f(w,-h,-d),f(w,h,-d),f(-w,h,-d)]; s.quad(A_,mat,at)
        for i,j in((0,1),(1,2),(2,3),(3,0)): s.quad([B_[i],B_[j],A_[j],A_[i]],side or mat,at)
        s.quad([B_[1],B_[0],B_[3],B_[2]],side or mat,at); s.outward(i0)
    def cyl(s,a,b,r,mat,at,n=10,cap=None,r2=None):
        i0=len(s.P); a,b=np.array(a,float),np.array(b,float); d=(b-a)/np.linalg.norm(b-a); e=np.cross(d,[0,0,1.]); e=np.cross(d,[0,1.,0]) if np.linalg.norm(e)<.3 else e; e/=np.linalg.norm(e); g=np.cross(d,e); u,v,k=cu(mat); r2=r2 or r; P=[];U=[];T=[]
        for i in range(n+1): w=2*np.pi*i/n; o=np.cos(w)*e+np.sin(w)*g; P+=[a+o*r,b+o*r2]; U+=[(u+k*i/n,v),(u+k*i/n,v+k)]
        for i in range(n): j=2*i; T+=[(j,j+2,j+3),(j,j+3,j+1)]
        s.add(P,U,T,at)
        for q,rr,sg in((a,r,-1),(b,r2,1)):
            u,v,k=cu(cap or mat); P=[q+sg*d*.002]; U=[(u+k/2,v+k/2)]; T=[]
            for i in range(n): w=2*np.pi*i/n; P.append(q+(np.cos(w)*e+np.sin(w)*g)*rr); U.append((u+k/2+k*.45*np.cos(w),v+k/2+k*.45*np.sin(w)))
            for i in range(n): T.append((0,1+i,1+(i+1)%n) if sg>0 else (0,1+(i+1)%n,1+i))
            s.add(P,U,T,at)
        s.outward(i0)
    def strip(s,pts,w,mat,at):
        """flat strap along points on the uniform"""
        pts=np.array(pts,float); u,v,k=cu(mat); P=[];U=[];T=[]
        for i,p in enumerate(pts):
            d=pts[min(i+1,len(pts)-1)]-pts[max(i-1,0)]; nrm=np.array([p[0]*.6,.0,p[2]]); nrm/=np.linalg.norm(nrm)+1e-9; e=np.cross(d,nrm); e/=np.linalg.norm(e)+1e-9; P+=[p-e*w/2,p+e*w/2]; U+=[(u,v+k*i/(len(pts)-1)),(u+k,v+k*i/(len(pts)-1))]
        for i in range(len(pts)-1): j=2*i; T+=[(j,j+1,j+3),(j,j+3,j+2)]; T+=[(j,j+3,j+1),(j,j+2,j+3)]
        s.add(P,U,T,at)
    def raw(s):
        return np.vstack(s.P),np.vstack(s.U),np.vstack(s.T)
    def outward(s,i0):
        """faces of the items added since i0 look away from their middle"""
        P=np.vstack(s.P[i0:]); c=(P.min(0)+P.max(0))/2; q=np.vstack(s.P)
        for j in range(i0,len(s.T)):
            t=s.T[j]; fn=np.cross(q[t[:,1]]-q[t[:,0]],q[t[:,2]]-q[t[:,0]]); w=((q[t].mean(1)-c)*fn).sum(1)<0; t[w]=t[w][:,::-1]
    def rgm(s):
        P,U,T=s.raw(); return write(P,U,T,[np.array(a) for a in s.B])
def rot(y,p,r):
    a=lambda c,s_,i,j:(lambda M:(M.__setitem__((i,i),c),M.__setitem__((j,j),c),M.__setitem__((i,j),-s_),M.__setitem__((j,i),s_),M)[-1])(np.eye(3)); f=lambda v,i,j:a(np.cos(v),np.sin(v),i,j); return f(-y,0,2)@f(p,1,2)@f(r,0,1)
def write(P,U,T,at,own=None):
    """into the slots of the hmg model's body; each vertex moves with the uniform's nearest vertex to its anchor"""
    r=Rgm(rd(F_HMG)); body=HI; assert len(P)<=len(body) and len(T)<=len(r.tri('body')),(len(P),len(T)); i=body[:len(P)]; V0=r.V.copy(); hat=np.unique(r.tri('hat'))
    memo={}
    def near(a):
        k=tuple(np.round(a,3))
        if k not in memo: memo[k]=HI[np.argmin(np.linalg.norm(HP[HI]-a,axis=1))]
        return memo[k]
    src=np.array([near(a) for a in at]) if own is None else own; r.V[i]=V0[src]; r.setpos(i,P); r.setuv(i,U.clip(0,.9995)); N=np.zeros((len(P),3)); fn=np.cross(P[T[:,1]]-P[T[:,0]],P[T[:,2]]-P[T[:,0]])
    for k in range(3): np.add.at(N,T[:,k],fn)
    N/=np.linalg.norm(N,axis=1)[:,None]+1e-9; r.setvec(i,20,N); t=np.cross([0,1,0],N); t[np.linalg.norm(t,axis=1)<.1]=[1,0,0]; r.setvec(i,24,np.cross(N,t)); r.setvec(i,28,t); r.put('body',i[T]); r.put('hat',np.full((1,3),int(hat[0]))); r.put('accessory_01',np.full((1,3),int(r.tri('accessory_01').min()))); return r.out(True)
WA=np.array([0,1.17,0]); 
def side(x,y,dep,back=True): return (x,y,(out(x,y,not back)-dep if back else out(x,y,True)+dep))
def breadbag(k): x=-.125; k.box(side(x,1.075,.030),(.19,.17,.055),'canvas',(x,1.13,-.11),yaw=np.pi+.45,side='canvas')
def canteen(k): x=-.175; z=out(-.15,1.1,False); k.cyl((x-.012,.985,z-.055),(x-.012,1.115,z-.055),.043,'felt',(x,1.13,-.09)); k.cyl((x-.012,1.115,z-.055),(x-.012,1.165,z-.055),.030,'black',(x,1.13,-.09),r2=.034)
def gastin(k): z=out(.05,1.16,False); k.cyl((-.055,1.118,z-.052),(.170,1.205,z-.045),.047,'tin',(.06,1.15,-.12),n=12)
def roll(k): z=out(0,1.42,False); k.cyl((-.155,1.44,z-.055),(.155,1.44,z-.055),.057,'camo',(0,1.42,-.12),n=12); [k.cyl((x-.009,1.44,z-.055),(x+.009,1.44,z-.055),.0605,'black',(0,1.42,-.12),n=12) for x in(-.09,.09)]
def pack(k):
    z=out(0,1.38,False); k.box((0,1.385,z-.048),(.25,.27,.085),'canvas',(0,1.40,-.12),yaw=np.pi); k.cyl((-.135,1.535,z-.05),(.135,1.535,z-.05),.038,'wool',(0,1.42,-.12),n=10); k.box((0,1.39,z-.108),(.105,.13,.05),'mess',(0,1.40,-.12),yaw=np.pi)
def shovel(k): x=.165; z=out(.14,1.08,False); k.box((x,1.07,z-.03),(.12,.17,.022),'black',(.15,1.13,-.09),yaw=np.pi-.5); k.cyl((x,1.15,z-.034),(x-.01,.83,z-.022),.012,'wood',(.15,1.13,-.09),n=6)
def mapcase(k): x=.165; k.box((x+.012,1.04,out(.14,1.10)+.012),(.15,.20,.03),'bcase',(.15,1.13,.07),yaw=.75)
def binos(k):
    y=1.375; z=out(0,y)+.034; 
    for sx in(-1,1): k.cyl((sx*.036,y-.055,z+.004),(sx*.036,y+.02,z),.024,'black',(0,1.42,.1),n=9,cap='lens'); k.cyl((sx*.031,y+.02,z),(sx*.031,y+.055,z-.004),.016,'black',(0,1.42,.1),n=8,cap='lens'); k.strip([(sx*.031,y+.03,z-.004)]+[(sx*(.031+.055*q),y+.03+.25*q,out(sx*(.031+.055*q),min(y+.03+.25*q,1.60))+.010) for q in(.25,.5,.75,1.)],.011,'brown',(0,1.45,.1))
    k.box((0,y+.012,z),(.045,.030,.018),'black',(0,1.42,.1))
def pouches(k,mat,h):
    for sx in(-1,1):
        for i in range(3): x=sx*(.068+.040*i); k.box((x,1.225-h/2+.02,out(x,1.2)+.020),(.036,h,.036),mat,(x,1.17,.1),yaw=sx*(.10+.22*i),side='canvas' if mat!='black' else None)
def kit(letter):
    k=Kit()
    for f in {'a':(breadbag,canteen),'b':(gastin,roll),'c':(binos,mapcase),'d':(pack,shovel,breadbag),'e':(lambda k:pouches(k,'mp',.17),breadbag),'f':(lambda k:pouches(k,'stg',.20),gastin)}[letter]: f(k)
    return k
def atlas():
    rg=np.random.RandomState(5); im=np.zeros((1024,1024,3),np.float32); g=cv2.GaussianBlur(rg.normal(0,1,(1024,1024)).astype(np.float32),(0,0),5)*8; f=rg.normal(0,1,(1024,1024)).astype(np.float32)
    C={'canvas':(48,66,68),'felt':(38,54,72),'tin':(44,58,54),'black':(24,24,26),'brown':(26,42,66),'camo':(70,92,88),'mp':(44,60,60),'stg':(42,60,64),'wool':(58,62,62),'lens':(52,46,40),'mess':(46,62,58),'wood':(52,86,122),'steel':(70,72,70),'oak':(50,80,60),'strap':(20,20,22),'bcase':(28,50,84)}
    for n,i in CELL.items():
        x,y=(i%4)*256,(i//4)*256; c=np.array(C[n],np.float32); s=np.s_[y:y+256,x:x+256]; im[s]=c*(1+.10*g[s]/8+.05*f[s])[...,None]
        im_=im[s].copy(); ln=lambda a,b,w,k:cv2.line(im_,a,b,tuple(float(v) for v in c*k),w,cv2.LINE_AA)
        if n in('canvas','mp','stg','bcase'):
            cv2.rectangle(im_,(6,6),(249,249),tuple(float(v) for v in c*.55),5); fl={'canvas':118,'mp':80,'stg':92,'bcase':140}[n]; im_[8:fl,8:248]*=1.12; ln((6,fl),(249,fl),6,.42); ln((6,fl+5),(249,fl+5),2,1.3)
            for xx in((128,) if n!='canvas' else (70,186)): cv2.rectangle(im_,(xx-14,fl-30),(xx+14,fl+44),tuple(float(v) for v in (c*.5 if n!='bcase' else c*.6)),-1); cv2.circle(im_,(xx,fl+22),8,(120,128,130),-1,cv2.LINE_AA)
        if n=='tin':
            for q in range(20,250,18): ln((0,q),(255,q),5,.62); ln((0,q+5),(255,q+5),2,1.3)
        if n=='camo': im_=splinter(256,256,.8,rg)*.66*(1+.08*g[s]/8)[...,None]
        if n=='felt': ln((128,0),(128,255),16,.45); ln((0,128),(255,128),16,.45)
        if n=='lens': cv2.circle(im_,(128,128),95,(92,70,50),-1,cv2.LINE_AA); cv2.circle(im_,(105,105),30,(150,130,110),-1,cv2.LINE_AA)
        if n=='mess': cv2.rectangle(im_,(8,8),(247,247),tuple(float(v) for v in c*.5),6); ln((0,90),(255,90),6,.5); ln((128,20),(128,200),14,.45)
        im[s]=im_
    return im.clip(0,255).astype(np.uint8)
def splinter(h,w,sc,rg):
    """splinter pattern 41: angular green and brown shapes and rain lines on greenish gray (BGR)"""
    im=np.full((h,w,3),(92,112,108),np.float32); S_=62*sc
    for col,n in(((44,70,52),.55),((40,58,82),.42)):
        for _ in range(int(n*h*w/(S_*S_))):
            c=np.array([rg.uniform(0,w),rg.uniform(0,h)]); a=rg.uniform(0,6.28); L=S_*rg.uniform(.7,1.3); W_=S_*rg.uniform(.3,.6); d=np.array([np.cos(a),np.sin(a)]); e=np.array([-d[1],d[0]]); P=[c-d*L*.6-e*W_*.2,c-d*L*.1-e*W_*.6,c+d*L*.25-e*W_*.15,c+d*L*.65-e*W_*.4,c+d*L*.45+e*W_*.35,c-d*L*.05+e*W_*.55]; cv2.fillPoly(im,[np.int32(P)],tuple(float(v) for v in col),cv2.LINE_AA)
    for _ in range(int(h*w/(150*sc*sc))): x,y=rg.randint(0,w),rg.randint(0,h); cv2.line(im,(x,y),(x+rg.randint(-1,2),y+int(rg.randint(6,15)*sc)),(42,68,50),1,cv2.LINE_AA)
    return im
def oak(h,w,sc,rg,spring=True):
    """oak leaf pattern: rounded dark and light blots with ragged edges and small rings (BGR)"""
    n=lambda s_:(lambda q:(q-q.mean())/q.std())(cv2.GaussianBlur(rg.normal(0,1,(h,w)).astype(np.float32),(0,0),s_)); A_,B_=n(15*sc),n(12*sc); r1=n(3*sc); base,lt,dk=(((48,66,84),(52,96,70),(28,38,32)) if spring else ((44,74,100),(40,78,134),(26,36,40)))
    im=np.full((h,w,3),base,np.float32); im[A_+.45*r1>.45]=lt; im[B_+.45*r1>.65]=dk; e=np.abs(A_+.45*r1-.45)<.10; im[e]=dk
    for _ in range(int(h*w/(900*sc*sc))): x,y=rg.randint(0,w),rg.randint(0,h); q=int(rg.uniform(2.5,5.5)*sc)+1; cv2.ellipse(im,(x,y),(q,max(1,int(q*.7))),rg.randint(0,180),0,360,tuple(float(v) for v in (dk if rg.rand()<.6 else lt)),-1,cv2.LINE_AA)
    return im
if __name__=='__main__':
    for l in 'abcdef': P,U,T=kit(l).raw(); print(l,len(P),len(T)); kit(l).rgm()
    cv2.imwrite('final_gear.png',atlas())
