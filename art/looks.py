exec(open('/work/asset/proj.py').read())
O='/work/out/uniform/'
def cap(t,tint,cx=.0): 
    c=Front(t,G['lod0_hat'],-.10,.10,1.88,2.01,5000); I,a=eagle(tint); c.image(I,a,cx,1.9665,.092); return c.back()
SS=cap(cv2.imread('ss_black_v4.png'),(196,199,202)); cv2.imwrite('ss_black_v5.png',SS); cv2.imwrite(O+'ss_uniform_eagle.png',SS)
# ---------- Major General: from the game's own officer uniform ----------
A=cv2.imread(O+'officer_uniform.png'); t=A.astype(np.float32); H,S_,V_=[x.astype(np.float32) for x in cv2.split(cv2.cvtColor(A,cv2.COLOR_BGR2HSV))]; yy,xx=np.mgrid[:1024,:1024]; L=t.mean(2)
soft=lambda m,s=1.:cv2.GaussianBlur(m.astype(np.float32),(0,0),s)[...,None]
def tint(m,col,ref,lo=.0,s=1.):
    global t; k=np.clip(L/ref,lo,2.6)[...,None]; m=soft(m,s); t=t*(1-m)+np.array(col,np.float32)*k*m
box=lambda a,b,c,d:(xx>=a)&(xx<c)&(yy>=b)&(yy<d)
b_,g_,r_=t[...,0],t[...,1],t[...,2]; redm=(r_>60)&(r_>2.2*g_)&(r_>2.2*b_); GOLD=(58,158,205)
tr=box(0,0,618,412); lamp=tr&(cv2.dilate((redm&tr).astype(np.uint8),np.ones((1,15),np.uint8))>0)&(yy>4)&(yy<388); lamp=cv2.morphologyEx(lamp.astype(np.uint8),cv2.MORPH_CLOSE,np.ones((41,3),np.uint8))>0
tint(tr,(86,98,101),68,.2,.6)                                                # trousers: stone grey
k=np.clip(L/ L[tr].mean(),.75,1.25)[...,None]; m=soft(lamp,.6); t=t*(1-m)+np.array((38,26,158),np.float32)*k*m   # wide red general's stripe
tun=box(0,412,704,895)&~box(0,562,704,602)|box(620,8,850,380)|box(660,792,1024,1024)|box(945,250,1024,322)|box(915,530,1000,620)
tint(tun&(V_<120)&~redm&(S_<110),(63,72,62),72,.15,.7)                       # tunic: field grey-green
crown=(box(700,388,790,570)|box(935,590,1024,792)|(box(30,945,642,1024)&(b_>1.12*r_)&~redm)); crown=cv2.morphologyEx(crown.astype(np.uint8),cv2.MORPH_CLOSE,np.ones((5,5),np.uint8))>0; tint(crown&~cv2.dilate(redm.astype(np.uint8),np.ones((3,3),np.uint8)).astype(bool),(63,72,62),44,.55,.8)
band=box(36,935,640,1024)&~((V_>95)&(S_<60)); 
tint(box(0,568,704,600)&~box(160,560,218,600),(26,46,78),30,.6,.8); t=np.where(soft(box(0,568,704,600)&~box(160,560,218,600),.5)>.5,np.minimum(t,np.array((52,88,140),np.float32)),t)           # brown leather belt
metal=((V_>105)&(S_<75)); btn=cv2.morphologyEx((metal&(box(0,412,704,840)|box(30,865,640,975)|box(160,560,218,602))).astype(np.uint8),cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))
n_c,lb_,st_,_c=cv2.connectedComponentsWithStats(btn); keep=[i for i in range(1,n_c) if (st_[i,1]>858) or (st_[i,4]>=25 and .45<st_[i,2]/st_[i,3]<2.6 and st_[i,4]>.5*st_[i,2]*st_[i,3])]; btn=np.isin(lb_,keep).astype(np.uint8); btn=cv2.dilate(btn,np.ones((2,2),np.uint8)); btn[750:766,230:290]=0; tint(btn>0,GOLD,165,.25,.6)
capred=(redm&(box(30,860,640,1024))); capred=cv2.dilate(capred.astype(np.uint8),np.ones((3,3),np.uint8))>0; tint(capred,GOLD,48,.55,.5)
for x0 in (40,278): bx=box(x0,820,x0+62,868); tint(bx&metal|bx&(L>85)&~redm,GOLD,150,.3,.5)
cap_col=(box(462,858,592,918)|box(118,800,262,892)); blue=(b_>1.18*r_)&cap_col; tint(blue,(34,44,28),34,.3,.7)                    # dark green collar
t=np.clip(t,0,255)
m=np.zeros((1024,1024),np.float32); m[862:934,748:820]=1; m=cv2.GaussianBlur(m,(0,0),3)[...,None]; t=t*(1-m)+np.roll(t,-78,1)*m   # no arm chevron on a general
# red collar patches with gold embroidery, drawn at 8x
Z=8; ov=np.zeros((120*Z,170*Z,3),np.float32); om=np.zeros((120*Z,170*Z),np.float32)
def pp(m,pts): cv2.fillPoly(m,[np.round(np.array(pts)*Z).astype(np.int32)],1.,cv2.LINE_AA)
for cx,ang in ((151.5,-55),(231.,55)):
    a_=np.radians(ang); al=np.array([np.cos(a_),np.sin(a_)]); ac=np.array([-al[1],al[0]]); c=np.array([cx-110,847.-790]); P=lambda l,k:c+l*al+k*ac
    m=np.zeros_like(om); pp(m,[P(-32,-13.5),P(32,-13.5),P(32,13.5),P(-32,13.5)]); ov=ov*(1-m[...,None])+np.array((36,24,165),np.float32)*m[...,None]; om=np.maximum(om,m)
    def gold(pts,col): 
        global ov; m=np.zeros_like(om); pp(m,pts); ov=ov*(1-m[...,None])+np.array(col,np.float32)*m[...,None]
    s1=1 if ang<0 else -1
    gold([P(-25*s1,-1.6),P(24*s1,-1.6),P(24*s1,1.6),P(-25*s1,1.6)],(70,175,222))
    for q in range(5):
        l0=(-20+10.5*q)*s1
        for sd in (-1,1):
            e=[P(l0+(5.8*np.cos(w)+3)*s1,sd*(5.6+3.6*np.sin(w))) for w in np.linspace(0,2*np.pi,20)]; gold(e,(52,150,205)); gold([P(l0+(3*np.cos(w)+3)*s1,sd*(5.4+1.5*np.sin(w))) for w in np.linspace(0,2*np.pi,14)],(105,205,240))
sm=lambda x:cv2.resize(x,(170,120),interpolation=cv2.INTER_AREA); al_=sm(om)[...,None]; reg=t[790:910,110:280]; t[790:910,110:280]=reg*(1-al_)+sm(ov)*al_
# seen from the front: eagle, crosses, red piping, badges
bb=box(178,788,218,828)&(t[...,2]>1.25*t[...,0])&(t[...,1]>t[...,0]); bb=cv2.dilate(bb.astype(np.uint8),np.ones((5,5),np.uint8))>0; t[bb]=(56,64,55)
f=Front(t,G['lod0_body'],-.16,.16,1.10,1.75,3200); I,a=eagle((40,165,215))
bk=f.mask([(-.156,1.612),(-.062,1.612),(-.092,1.560),(-.126,1.560)])*0
f.image(cv2.flip(I,1)*0+np.array((34,46,30),np.float32),np.clip(cv2.GaussianBlur(cv2.dilate(a,np.ones((45,45),np.uint8)),(0,0),6),0,1),-.106,1.586,.094,.4); f.image(I,a,-.106,1.586,.086,.5)
f.line([(-.0150,1.688),(-.0185,1.655),(-.0190,1.60),(-.0200,1.50),(-.0205,1.42),(-.0195,1.385),(-.0180,1.30),(-.0170,1.250)],.0052,(34,26,150)); f.line([(-.0150,1.183),(-.0135,1.155)],.0052,(34,26,150))
def cross(cx,cy,r):
    for q,c in ((r,(188,192,196)),(r*.83,(24,23,24))):
        for w in range(4):
            w*=np.pi/2; R_=lambda x,y:(cx+x*np.cos(w)-y*np.sin(w),cy+x*np.sin(w)+y*np.cos(w)); d=(r-q); f.put(f.mask([R_(-.10*r-d*-.2,0),R_(-(.46*r-d*1.3),q),R_(.46*r-d*1.3,q),R_(.10*r+d*-.2,0)]),c)
    f.put(f.mask([(cx-.12*r,cy-.12*r),(cx+.12*r,cy-.12*r),(cx+.12*r,cy+.12*r),(cx-.12*r,cy+.12*r)]),(24,23,24))
medal(f,.0,1.634,.054,.62)            # Knight's Cross at the neck
medal(f,.098,1.478,.050)                                                                            # Iron Cross 1st class
def disc(cx,cy,r,c1,c2):
    e=lambda k:[(cx+k*r*np.cos(w),cy+k*r*1.2*np.sin(w)) for w in np.linspace(0,2*np.pi,40)]; f.put(f.mask(e(1.12)),(12,12,12)); f.put(f.mask(e(1)),c1); f.put(f.mask(e(.62)),c2)
disc(.098,1.432,.0115,(52,54,58),(24,24,26))
for d,c in ((-.0055,(20,20,22)),(-.0028,(225,228,230)),(0,(34,26,165)),(.0028,(225,228,230)),(.0055,(20,20,22))): f.line([(-.017+d*.8,1.580+d*.6),(.004+d*.8,1.556+d*.6)],.0030,c)
t=f.back(); GEN=cap(t,(40,165,215)); cv2.imwrite('general_v1.png',GEN); cv2.imwrite(O+'major_general_uniform.png',GEN)
P=lambda im,n:cv2.putText(im.copy(),n,(16,36),cv2.FONT_HERSHEY_SIMPLEX,.85,(255,255,255),2,cv2.LINE_AA); HH=1000
row=lambda T,n:np.hstack([P(view(T,0,HH,600),n),P(view(T,80,HH,480),'LEFT SIDE'),P(view(T,180,HH,600),'BACK'),P(np.vstack([view(T,0,480,620,1.83,2.01),view(T,0,520,620,1.42,1.75)]),'CAP AND CHEST')])
cv2.imwrite(O+'Uniform layout - SS and Major General.png',np.vstack([row(SS,'SS OFFICER'),row(GEN,'MAJOR GENERAL')]))
