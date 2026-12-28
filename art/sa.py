exec(open('/work/asset/proj.py').read())
O='/work/out/uniform/'; A=cv2.imread(O+'officer_uniform.png'); t=A.astype(np.float32); yy,xx=np.mgrid[:1024,:1024]
box=lambda a,b,c,d:(xx>=a)&(xx<c)&(yy>=b)&(yy<d)
soft=lambda m,s=1.:cv2.GaussianBlur(m.astype(np.float32),(0,0),s)[...,None]
# take off what an SA shirt does not have: collar tabs, shoulder boards, ribbon bar, arm chevron, red edges
tile=np.tile(A[640:700,560:640].astype(np.float32),(18,13,1))[:1024,:1024]
tile=61+.45*(tile-cv2.GaussianBlur(tile,(0,0),9)); tile=tile.mean(2,keepdims=True)*np.array((.98,1.03,1.0),np.float32)
def clear(m,s=1.5):
    global t; m=soft(m,s); t=t*(1-m)+tile*m
clear(box(36,818,104,870)); clear(box(276,818,346,870)); clear(box(228,746,292,768)); clear(box(118,796,262,892)&~box(186,802,208,820)); clear(box(462,858,592,922)); clear(box(395,845,450,874)); clear(box(615,845,668,874)); clear(box(645,868,664,905)); clear(box(696,366,728,388))
m=soft(box(748,862,820,934),3); t=t*(1-m)+np.roll(t,-78,1)*m
H_,S_,V_=[x.astype(np.float32) for x in cv2.split(cv2.cvtColor(np.clip(t,0,255).astype(np.uint8),cv2.COLOR_BGR2HSV))]; L=t.mean(2)
def tint(m,col,ref,lo=0.,hi=2.4,s=.8):
    global t; k=np.clip(L/ref,lo,hi)[...,None]; m=soft(m,s); t=t*(1-m)+np.array(col,np.float32)*k*m
tr=box(0,0,618,412); red=(t[...,2]>50)&(t[...,2]>1.9*t[...,1]); q=soft(cv2.dilate((red&tr).astype(np.uint8),np.ones((3,7),np.uint8)),1.2); t=t*(1-q)+np.roll(t,34,1)*q; L=t.mean(2)
tint(tr,(84,76,68),70,.2)                                                            # grey-blue breeches as in the picture
btn=cv2.dilate(((V_>115)&(S_<70)&(box(0,412,704,840)|box(160,560,218,602))).astype(np.uint8),np.ones((3,3),np.uint8))
n,lb,st,_=cv2.connectedComponentsWithStats(btn); btn=np.isin(lb,[i for i in range(1,n) if st[i,4]>=40 and .5<st[i,2]/st[i,3]<2.2])
shirt=(box(0,412,704,930)&~box(0,565,704,602)&~box(335,700,402,862)&~box(0,875,172,945)&~box(180,872,500,960)&~box(580,878,655,952))|box(620,8,850,392)|box(645,792,1024,1024)|box(945,250,1024,322)|box(915,530,1000,620)|box(100,790,290,905); shirt&=~box(784,316,1024,535); shirt&=~box(701,400,930,792)
nk=np.zeros((1024,1024),np.uint8)
for q in G['lod0_body']:
    if pos[q][:,1].min()>1.63: cv2.fillPoly(nk,[(UV[q]*1024).astype(np.int32)],1)
nk=cv2.dilate(nk,np.ones((5,5),np.uint8))>0; neck=nk&~shirt; L[neck]=np.clip(L[neck],45,80); shirt|=nk; btn&=~nk
tint(shirt&~btn,(38,70,94),66,.25)                                                   # brown shirt
tint(box(0,566,704,601)&~box(160,558,218,602),(20,36,62),32,.6,1.15); tint(box(158,556,220,604)&(L<=70),(20,36,62),40,.5,1.1); tint(btn,(26,40,52),150,.3); tint(box(160,558,218,602)&(L>70),(50,140,190),165,.3)
t=np.clip(t,0,255)
# from the front: open shirt collar, tie, strap, medals
f=Front(t,np.vstack([G['lod0_body']]),-.20,.20,1.12,1.77,3000)
yf,xf=np.mgrid[:f.H,:f.W]; wx=xf/f.K+f.x0; wy=f.y1-yf/f.K
cl=f.o[int((1.77-1.625)*3000):int((1.77-1.585)*3000),int((.2-.135)*3000):int((.2-.075)*3000)]; cl=cl.mean((0,1))+.6*(cl-cv2.GaussianBlur(cl,(0,0),40)); cl=np.tile(np.hstack([cl,cl[:,::-1]]),(20,6,1)); cl=cl[:f.H,:f.W] if cl.shape[1]>=f.W else np.tile(cl,(1,3,1))[:f.H,:f.W]
sm=lambda pts,s=6:cv2.GaussianBlur(f.mask(pts),(0,0),s)
f.put(sm([(-.032,1.70),(.032,1.70),(.030,1.45),(-.030,1.45)],8),cl)                   # old front edge and top buttons go
D=(14,26,36); E_=(62,102,130)
f.put(sm([(-.014,1.70),(.014,1.70),(.012,1.664),(.030,1.43),(.004,1.385),(-.024,1.43),(-.012,1.664)],9)*.7,D)
f.put(f.mask([(-.0105,1.672),(.0105,1.672),(.021,1.52),(.0265,1.425),(.002,1.392),(-.0225,1.425),(-.017,1.52)]),(24,22,22)); f.put(f.mask([(-.0155,1.71),(.0155,1.71),(.0105,1.668),(-.0105,1.668)]),(31,29,29)); f.line([(-.0105,1.668),(.0105,1.668)],.0028,(6,6,6))
for a,b in (((-.005,1.655),(-.011,1.45)),((.007,1.60),(.013,1.44))): m=np.zeros((f.H,f.W),np.uint8); cv2.line(m,tuple(f.px(a).astype(int)),tuple(f.px(b).astype(int)),255,14,cv2.LINE_AA); f.put(cv2.GaussianBlur(m/255.,(0,0),7).astype(np.float32)*.6,(62,58,56))
for s in (-1,1):                                                                      # shirt collar points
    w=[(s*.012,1.695),(s*.030,1.745),(s*.095,1.745),(s*.090,1.690),(s*.052,1.628)]; f.put(sm([(x,y-.004) for x,y in w],8)*.65,D); f.put(f.mask(w),cl); f.line([w[0],w[4],w[3]],.0050,D); f.line([(s*.014,1.697),(s*.052,1.6325),(s*.0875,1.691)],.0024,E_)
def strap(x0,y0,x1,y1,buckle=True):
    p=np.array([(x0,y0),(x1,y1)]); d=(p[1]-p[0])/np.linalg.norm(p[1]-p[0]); n=np.array([-d[1],d[0]])*.0135; Q=lambda k:[tuple(p[0]+n*k),tuple(p[1]+n*k),tuple(p[1]-n*k),tuple(p[0]-n*k)]
    f.put(sm(Q(1.35),7)*.7,(8,16,24)); f.put(f.mask(Q(1)),(22,42,76)); f.put(f.mask(Q(.72)),(28,54,96)); f.line([tuple(p[0]+n*.2),tuple(p[1]+n*.2)],.003,(42,78,126))
    if buckle:
        c=p[0]+(p[1]-p[0])*.50; e=d*.014; g=n*1.35; R=[c-e-g,c+e-g,c+e+g,c-e+g]; f.line([tuple(r) for r in R+[R[0]]],.0045,(70,160,205))
        for k in (.18,.24,.30): h=p[0]+(p[1]-p[0])*k; f.put(f.mask([tuple(h+np.array([np.cos(w),np.sin(w)])*.0024) for w in np.linspace(0,6.28,12)]),(8,14,20))
strap(-.150,1.690,.128,1.205)
def cross(cx,cy,r):
    for q,c in ((r,(186,190,194)),(r*.8,(24,23,24))):
        for w in range(4):
            w*=np.pi/2; R=lambda x,y:(cx+x*np.cos(w)-y*np.sin(w),cy+x*np.sin(w)+y*np.cos(w)); k=q/r; f.put(f.mask([R(-.10*r*k,0),R(-.46*r*k,q),R(.46*r*k,q),R(.10*r*k,0)]),c)
medal(f,.106,1.452,.052,.75)
t=f.back().astype(np.float32); pos*=np.array([-1,1,-1],np.float32); f=Front(t,G['lod0_body'],-.20,.20,1.12,1.77,3000); strap(.125,1.665,-.128,1.205,False); t=f.back(); pos*=np.array([-1,1,-1],np.float32)
cv2.imwrite('/tmp/base1.png',t)
sh_s=-.014; exec(open('/work/asset/armband.py').read()); SA=np.clip(res,0,255).astype(np.uint8); cv2.imwrite('/work/asset/sa_v1.png',SA); cv2.imwrite(O+'sa_uniform.png',SA)
