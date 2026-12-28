"""25 Dec: the four political leaders. Uniforms after period photographs; no gameplay here"""
import cv2,numpy as np,os,meshes as M_; os.chdir('/work/asset'); src_=open('troop.py').read(); exec(src_[:src_.index("BR=(19")]); YY,XX=np.mgrid[:1024,:1024]; LEGS_=(YY<412)&(XX<618)
def uvmask(m,poly):
    """area drawn on the front of the man -> area of the picture"""
    use(m); f=Front(np.zeros((1024,1024,3),np.uint8),G['lod0_body'],-.26,.26,1.0,1.77,1700); f.put(f.mask(poly),(255,255,255)); return f.back().astype(np.float32).mean(2)/255
def front(m,t): use(m); return Front(t.clip(0,255).astype(np.uint8),G['lod0_body'],-.26,.26,1.0,1.77,1700)
def wipe(f,polys,r=9):
    m=np.zeros(f.c.shape[:2],np.float32)
    for p in polys: m=np.maximum(m,f.mask(p))
    m=((m>.3)&(f.id>=0)).astype(np.uint8); m=cv2.dilate(m,np.ones((5,5),np.uint8)); im=f.c.clip(0,255).astype(np.uint8); q=cv2.inpaint(im,m,r,cv2.INPAINT_TELEA).astype(np.float32); q+=np.random.RandomState(1).normal(0,2,m.shape)[...,None]; f.c=np.where(m[...,None]>0,q,f.c).astype(np.float32)
box=lambda a,b,c,d:[(a,b),(c,b),(c,d),(a,d)]
def circ(x,y,r,n=28): return [(x+r*np.cos(w),y+r*np.sin(w)) for w in np.linspace(0,2*np.pi,n)]
def cross(f,cx,cy,r):
    for q,c in ((r,(150,154,158)),(r*.80,(20,19,20))):
        for w in range(4):
            w*=np.pi/2; R=lambda x,y:(cx+x*np.cos(w)-y*np.sin(w),cy+x*np.sin(w)+y*np.cos(w)); f.put(f.mask([R(-.12*q,0),R(-.48*q,q),R(.48*q,q),R(.12*q,0)]),c)
def beltless(t,y0,y1,x1):
    """cloth goes on where the belt was"""
    a=cv2.GaussianBlur(t[y0-8:y0-2,:x1],(1,1),0).mean(0); b=t[y1+2:y1+8,:x1].mean(0); md=lambda v:np.clip(v,np.median(v,0)*.86,np.median(v,0)*1.14); a,b=md(a),md(b); k=np.linspace(0,1,y1-y0)[:,None,None]; g=np.random.RandomState(2).normal(0,1.6,(y1-y0,x1))[...,None]; t[y0:y1,:x1]=a[None]*(1-k)+b[None]*k+g; return t
def cloth(t,m,col,p=1.):
    L=t.mean(2); g=(L/np.median(L[m>.5])).clip(.35,1.35)[...,None]**p; k=cv2.GaussianBlur(m.astype(np.float32),(0,0),.7)[...,None]; return t*(1-k)+np.array(col,np.float32)*g*k
V20=[(-.050,1.705),(-.046,1.66),(-.028,1.60),(-.004,1.558),(.020,1.60),(.041,1.66),(.047,1.705),(.047,1.77),(-.050,1.77)]; ARM=lambda t:((t[...,2]>1.7*t[...,1])&(t[...,2]>50))
def band_(t):
    m=(ARM(t)&(YY>560)&(XX>690)).astype(np.uint8); m=cv2.morphologyEx(m,cv2.MORPH_CLOSE,np.ones((41,41),np.uint8)); return cv2.dilate(m,np.ones((3,3),np.uint8))>0
def flatfill(f,polys):
    c=np.median(f.c[(f.mask(box(-.16,1.40,-.03,1.46))>.5)],0)
    for p in polys: f.put(cv2.GaussianBlur(f.mask(p),(0,0),3),c*(.94))
def neutral(t,m):
    """dark grey on steps that the game's picture format can hold without a colour cast"""
    L=t.mean(2); q=np.round(L/8.226+np.random.RandomState(6).uniform(-.35,.35,L.shape)).clip(1,20); g=np.stack([q*8.226,q*8.095,q*8.226],2); k=m&(L<70)&(t.max(2)-t.min(2)<14); o=t.copy(); o[k]=g[k]; return o
def leader():
    t=F('ss_white_tunic').astype(np.float32); shirt=uvmask('officer',V20); t=beltless(t,548,622,706); f=front('officer',t)
    wipe(f,[box(-.118,1.612,-.042,1.695),box(.040,1.612,.112,1.695),box(.085,1.545,.170,1.578)]); t=f.back().astype(np.float32)
    arm=band_(t); capz=(((YY>922)&(XX<660))|((YY>855)&(XX>245)&(XX<470))); m=(~arm)&(~capz)&~LEGS_&~((XX>702)&(XX<1024)&(YY>266)&(YY<792)&(t.mean(2)<60)); t=np.where(arm[...,None],t,cloth(t,m,(25,38,53),1.0)*1.0+0*t); s=F('ss_white_tunic').astype(np.float32); k=shirt[...,None]; t=t*(1-k)+s*k
    tie=(shirt>.5)&(s.mean(2)<75); t=cloth(t,tie,(25,38,53),.4); f=front('officer',t); flatfill(f,[box(-.25,1.645,-.092,1.70),box(.092,1.645,.25,1.70)])
    for y in (1.478,1.385,1.288,1.185): f.put(f.mask(circ(.011,y,.0125)),(12,18,24)); f.put(f.mask(circ(.011,y,.0110)),(118,124,128)); f.put(f.mask(circ(.0085,y+.003,.0045)),(160,164,168))
    cross(f,.098,1.462,.024); f.put(f.mask(circ(.098,1.412,.0125)),(70,72,74)); f.put(f.mask(circ(.098,1.412,.0095)),(18,18,19)); f.put(f.mask(circ(.003,1.625,.0085)),(120,132,138)); f.put(f.mask(circ(.003,1.625,.0070)),(24,24,120)); f.put(f.mask(circ(.003,1.625,.0045)),(170,172,174)); cv2.imwrite('final_t140.png',f.back().clip(0,255).astype(np.uint8))
def marshal():
    t=F('t48b').astype(np.float32); g=F('t50').astype(np.float32); z=(YY>850)&(XX<660); z&=~((YY<905)&(XX>95)&(XX<285)); t[z]=g[z]; h=cv2.cvtColor(t.clip(0,255).astype(np.uint8),cv2.COLOR_BGR2HSV).astype(int); BL=(80,75,66)
    col=~z&~LEGS_&(h[...,0]>38)&(h[...,0]<100)&(h[...,1]>22)&~((XX>702)&(YY>266)&(YY<792)); L=t.mean(2); dark=col&(h[...,1]>110); t2=t.copy(); t2[dark]*=np.median(L[col&~dark])/max(np.median(L[dark]),1); t=cloth(t2,col,BL,.62); cap=z&(h[...,0]>38)&(h[...,0]<100)&(h[...,1]>22); t=cloth(t,cap,(86,82,74),.8); t=cloth(t,LEGS_,(74,69,61),.9)
    BT=((XX>788)&(YY>266)&(YY<530))|((XX>702)&(XX<930)&(YY>530)&(YY<792)); lea=(h[...,0]<14)&(h[...,1]>110)&~z&~LEGS_&~BT&(YY<870)&((YY>545)|(XX>850)); t=cloth(t,lea,(22,26,50),.9); L2=t.mean(2); t=np.where(BT[...,None],np.repeat(np.minimum(L2*.45,46)[...,None],3,2),t)
    for a,b,c_,d in((700,386,790,524),(926,590,1024,760)): q=np.zeros((1024,1024),bool); q[b:d,a:c_]=True; t=cloth(t,q&~BT|q&(XX>930),(86,82,74),.6)
    f=front('officer',t)
    for s in(-1,1):   # white collar patches, silver cord, crossed batons in gold
        q=[(s*.030,1.668),(s*.068,1.700),(s*.080,1.660),(s*.046,1.632)]; f.put(f.mask(q),(150,152,154)); c=np.mean(q,0); q2=[tuple(c+(np.array(p)-c)*.84) for p in q]; f.put(f.mask(q2),(118,122,126)); d=np.array(q[1])-np.array(q[3]); e=np.array(q[0])-np.array(q[2]); f.line([tuple(c-d*.30),tuple(c+d*.30)],.0042,(40,120,150)); f.line([tuple(c-e*.30),tuple(c+e*.30)],.0042,(40,120,150))
    cross(f,.0,1.625,.030); cross(f,.098,1.475,.025); f.put(f.mask(circ(.098,1.425,.0155)),(120,126,130)); f.put(f.mask(circ(.098,1.425,.0115)),(40,110,140)); f.put(f.mask(circ(.098,1.425,.0060)),(120,126,130))
    cv2.imwrite('final_t141.png',f.back().clip(0,255).astype(np.uint8))
def minister():
    t=F('ss_leather_coat').astype(np.float32); V=[(-.075,1.77),(-.062,1.68),(-.028,1.615),(.004,1.585),(.032,1.615),(.055,1.68),(.075,1.77)]; shirt=uvmask('coat',V)>.5; s=t.copy(); t=beltless(t,440,500,770); f=front('coat',t); wipe(f,[box(-.150,1.625,-.058,1.705),box(.050,1.625,.138,1.705)]); t=f.back().astype(np.float32); z=((YY>930)&(XX<720))|((YY>860)&(XX>245)&(XX<560)); m=~z&~((XX>770)&(YY<540)); t=cloth(t,m,(31,31,31),1.); t[shirt]=s[shirt]; f=front('coat',t); f.put(f.mask([(-.016,1.690),(.016,1.690),(.013,1.672),(-.013,1.672)]),(24,24,25)); f.put(f.mask([(-.012,1.673),(.012,1.673),(.020,1.60),(.004,1.584),(-.013,1.60)]),(38,38,40)); f.line([(-.005,1.668),(-.007,1.605)],.002,(60,60,62))
    for x,y in((-.108,1.518),(.108,1.518),(-.075,1.394),(.086,1.394),(-.060,1.278),(.070,1.278),(-.060,1.152),(.070,1.152)): f.put(f.mask(circ(x,y,.0095)),(12,12,13)); f.put(f.mask(circ(x-.001,y+.001,.0078)),(46,46,48))
    cv2.imwrite('final_t142.png',neutral(f.back().astype(np.float32),m|(YY<900)).clip(0,255).astype(np.uint8))
def reichsfuehrer():
    s=F('ss_white_tunic').astype(np.float32); shirt=uvmask('officer',V20)>.5; t=s.copy(); arm=band_(t); belt=(YY>566)&(YY<607)&(XX<706); z=(((YY>922)&(XX<660))|((YY>855)&(XX>245)&(XX<470))); lum=t.mean(2); m=~arm&~z&~LEGS_&~belt&~shirt&(t.max(2)-t.min(2)<40); t=cloth(t,m,(25,25,25),1.2); bk=belt&~((XX>158)&(XX<220)); t=cloth(t,bk,(112,116,118),.25); f=front('officer',t)
    for sg in(-1,1):   # patches: white cord, three leaves in a wreath
        q=[(sg*.047,1.690),(sg*.056,1.628),(sg*.106,1.619),(sg*.099,1.681)]; f.put(f.mask(q),(150,152,154)); c=np.mean(q,0); f.put(f.mask([tuple(c+(np.array(p)-c)*.86) for p in q]),(17,17,18))
        for a in(-38,0,38): a=np.radians(90+a); d=np.array([np.cos(a),np.sin(a)]); n=np.array([-d[1],d[0]]); b=c-np.array([0,.017]); f.put(f.mask([tuple(b+d*l+n*w) for l,w in((0,0),(.010,.0050),(.022,.0052),(.032,0),(.022,-.0052),(.010,-.0050))]),(140,143,146))
    # silver cords from the right shoulder
    for k,(dx,dy) in enumerate(((0,0),(-.018,.030),(-.034,.058))):
        p=[(-.165+dx*.4,1.668),(-.150+dx,1.58+dy),(-.110+dx*.6,1.505+dy),(-.055,1.485+dy*.8),(.004,1.520+dy*.35)]; P=[]; 
        for i in range(41): u=i/40.*(len(p)-1); j=min(int(u),len(p)-2); w=u-j; w=w*w*(3-2*w); P.append(tuple(np.array(p[j])*(1-w)+np.array(p[j+1])*w))
        f.line(P,.0115,(12,12,13)); f.line(P,.0090,(150,153,156))
        for i in range(0,40,2): a,b=np.array(P[i]),np.array(P[i+1]); n=np.array([-(b-a)[1],(b-a)[0]]); n/=np.linalg.norm(n)+1e-9; f.line([tuple(a-n*.004),tuple(b+n*.004)],.0014,(84,86,88))
    cv2.imwrite('final_t143.png',neutral(f.back().astype(np.float32),YY<930).clip(0,255).astype(np.uint8))
def body3d(kind):
    """place on the man for every pixel of the picture"""
    import legs2 as L2; b=M_.coat(False) if kind=='coat' else M_.officer(False,True); r=L2.Rgm(b); T=r.tri('lod0_body'); T=T[(T[:,0]!=T[:,1])&(T[:,1]!=T[:,2])&(T[:,0]!=T[:,2])]; return L2.pmap(r.pos(),r.uv(),T)
def tidy():
    """leftovers of the source pictures: green sleeve on the light blue uniform, white corners behind the collar"""
    M=body3d('officer'); X,Y,Z=[np.nan_to_num(M[...,i],nan=-9.) for i in range(3)]
    t=cv2.imread('final_t141.png').astype(np.float32); h=cv2.cvtColor(t.astype(np.uint8),cv2.COLOR_BGR2HSV).astype(int); m=(Y>1.0)&(h[...,0]>38)&(h[...,0]<92)&(h[...,1]>28)&~((Y>1.58)&(Z>.0)); m=cv2.dilate(m.astype(np.uint8),np.ones((3,3),np.uint8))>0; t=cloth(t,m,(80,75,66),.6); cv2.imwrite('final_t141.png',t.clip(0,255).astype(np.uint8))
    for n in('t140','t143'):
        t=cv2.imread('final_%s.png'%n).astype(np.float32); L=t.mean(2); sat=t.max(2)-t.min(2); m=(Y>1.50)&(L>70)&(sat<45)&((Z<.045)|(np.abs(X)>.075)&(n=='t140'))&(np.abs(X)>.03)
        if n=='t143': m&=np.abs(X)<.115; m&=~((X>.06)&(Z>.03))&~((X<-.06)&(Z>.03))
        m=cv2.dilate(m.astype(np.uint8),np.ones((7,7),np.uint8))>0; g=(Y>1.45)&(L<70)&(Z<.05); c=np.median(t[g],0); t=np.where(cv2.GaussianBlur(m.astype(np.float32),(0,0),1)[...,None]>.5,c*(1+np.random.RandomState(3).normal(0,.05,L.shape)[...,None]),t); cv2.imwrite('final_%s.png'%n,t.clip(0,255).astype(np.uint8))
    # white holster like his belt
    t=cv2.imread('final_t143.png').astype(np.float32); q=(XX>850)&(YY<252); L=t.mean(2); g=(L/np.median(L[q])).clip(.5,1.5)[...,None]**.45; t=np.where(q[...,None],np.array((112,116,118),np.float32)*g,t); cv2.imwrite('final_t143.png',t.clip(0,255).astype(np.uint8))
def armband():
    """plain gray armband with dark edges on the sleeve of the leather coat, same place as the party armband of look 23"""
    s=cv2.imread('final_t23.png'); t=cv2.imread('final_t142.png').astype(np.float32); r=ARM(s)&(XX>760)&(YY>765); L=cv2.GaussianBlur(cv2.imread('final_t142.png').mean(2).astype(np.float32),(0,0),2); g=np.random.RandomState(7).normal(0,.035,L.shape)
    for y in range(774,1015):
        x=np.where(r[max(765,y-1):y+2].any(0))[0]
        if len(x)<20: continue
        a,b=x.min(),x.max(); i=np.arange(a,b+1); e=np.minimum(i-a,b-i); v=(112*np.clip(L[y,i]/24.,.75,1.2)*(1+g[y,i]))[:,None]*np.array((1.,.99,.97)); v[(e>5)&(e<10)]=(24,24,25); t[y,i]=v
    cv2.imwrite('final_t142.png',t.clip(0,255).astype(np.uint8))
def run():
    leader(); marshal(); minister(); reichsfuehrer(); tidy(); armband(); import touch169; touch169.run(); import json; T=json.load(open('/tmp/designs.json')); T.update({'140':['o','t140'],'141':['o','t141'],'142':['c','t142'],'143':['o','t143'],'144':['o','ss_gray_general_blackpants'],'145':['open','t76|t98n|h'],'146':['open','t95m|t98n|h'],'147':['open','t75|t98n|h'],'148':['open','t42|t98n']}); json.dump(T,open('/tmp/designs.json','w'))
if __name__=='__main__':
    run(); r=[]
    for n,m in(('t140','officer'),('t141','officer'),('t142','coat'),('t143','officer')): f=front(m,F(n)); r.append(cv2.resize((f.c*1.9).clip(0,255).astype(np.uint8),(620,918)))
    cv2.imwrite('/tmp/c.png',np.hstack(r))
