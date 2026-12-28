exec(open('/work/asset/kit.py').read())
O='/work/out/uniform/'; yy,xx=np.mgrid[:1024,:1024]
box=lambda a,b,c,d:(xx>=a)&(xx<c)&(yy>=b)&(yy<d)
soft=lambda m,s=1.:cv2.GaussianBlur(m.astype(np.float32),(0,0),s)[...,None]
def tint(t,m,col,ref,lo=.2,hi=2.2,s=.8):
    k=np.clip(t.mean(2)/ref,lo,hi)[...,None]; m=soft(m,s); return t*(1-m)+np.array(col,np.float32)*k*m
def hsv(t): return [x.astype(np.float32) for x in cv2.split(cv2.cvtColor(np.clip(t,0,255).astype(np.uint8),cv2.COLOR_BGR2HSV))]
def cross(f,cx,cy,r):
    for q,c in ((r,(186,190,194)),(r*.8,(24,23,24))):
        for w in range(4):
            w*=np.pi/2; R=lambda x,y:(cx+x*np.cos(w)-y*np.sin(w),cy+x*np.sin(w)+y*np.cos(w)); k=q/r; f.put(f.mask([R(-.10*r*k,0),R(-.46*r*k,q),R(.46*r*k,q),R(.10*r*k,0)]),c)
def badge(t,g,col):
    c=Front(t,g,-.10,.10,1.88,2.01,5000); I,a=eagle(col); c.image(I,a,0.,1.9665,.092); return c.back()
GOLD=(58,158,205); SILV=(196,199,202); LB=(26,44,72)
use('officer'); off=cv2.imread(O+'officer_uniform.png').astype(np.float32); ss5=cv2.imread('ss_black_v5.png')
BOOT=box(701,520,930,793)|box(784,268,1020,533)|box(618,300,702,414); poly=lambda p:cv2.fillPoly(np.zeros((1024,1024),np.uint8),[np.int32(p)],1)>0; HOL=box(850,0,1024,252)|(poly([(619,304),(645,298),(655,345),(699,385),(699,416),(619,412)])&(off.mean(2)<26)&(yy>(xx-655)*1.05+343))
# ---- 1 SS: finished texture ----
# ---- 2 SA: brown breeches, dark brown boots and holster ----
sa=cv2.imread('sa_v1.png').astype(np.float32); sa=tint(sa,box(0,0,618,412),(25,40,58),68,.25,1.8)
sa=tint(sa,(box(701,520,930,793)|box(786,324,1020,533)|box(852,268,980,533)|HOL)&~box(701,390,784,533),(18,30,52),24,.35,3.2); SA=np.clip(sa,0,255).astype(np.uint8)
# ---- 3 General: brown holster, clean cap ----
g=cv2.imread('general_v1.png').astype(np.float32); h,s,v=hsv(g); FG=(63,72,62)
g=tint(g,HOL,LB,24,.35,3.); cr=box(37,957,640,1003); gold=(v>95)&(s>90)&(h>8)&(h<32); keep=cv2.dilate(gold.astype(np.uint8),np.ones((3,3),np.uint8))>0
lo=cv2.GaussianBlur(off.mean(2),(0,0),2.5); m=soft(cr&~keep,.7); g=g*(1-m)+np.array(FG,np.float32)*.9*np.clip(lo/lo[cr].mean(),.75,1.25)[...,None]*m
rd=((h<6)|(h>172))&(s>140)&box(30,995,642,1024); g=tint(g,rd,GOLD,45,.6,1.3,.5); GEN=np.clip(g,0,255).astype(np.uint8)
# ---- 5 Wehrmacht soldier (helmet) ----
use('hmg'); t=tex(C+'hmg/hmg_dif.rgt').astype(np.float32); h,s,v=hsv(t); leather=(t[...,0]>1.12*t[...,1])&box(0,380,345,1024)
red=((h<9)|(h>172))&(s>150)&(v>60)&box(0,400,95,720); t=tint(t,cv2.dilate(red.astype(np.uint8),np.ones((2,2),np.uint8))>0,(196,200,202),75,.5,1.2,.5)
yel=(h>14)&(h<32)&(s>70)&(v>95)&box(30,430,95,700); t=tint(t,yel,(186,190,192),140,.4,1.3,.5)
belt=box(300,390,340,1012)&(v<95); n_,lb_,st_,_=cv2.connectedComponentsWithStats(cv2.morphologyEx(leather.astype(np.uint8),cv2.MORPH_OPEN,np.ones((5,5),np.uint8))); leather=cv2.dilate(np.isin(lb_,[i for i in range(1,n_) if st_[i,4]>500]).astype(np.uint8),np.ones((5,5),np.uint8))>0; leather&=(box(0,395,305,480)|box(0,635,305,712)|box(0,760,305,990)); o0=t.copy()
t=tint(t,(leather|belt)&(v<130),(30,31,34),42,.3,2.4)
t=tint(t,box(0,0,574,383),(42,53,64),44,.45,1.6,.8)                                       # stone-brown trousers
grn=~leather&~belt&~red&~yel&(v<112)&~(o0[...,2]>1.12*o0[...,1])&~box(300,388,342,1012)&~box(0,0,580,385)&~box(690,265,1000,760); t=tint(t,grn,(50,64,55),46,.35,1.7,.7)
t=tint(t,box(705,268,1024,506)|box(698,512,1024,752),(26,28,31),44,.25,2.4)
f=Front(t,G['body'],-.2,.2,1.3,1.8,3000); I,a=eagle(SILV); f.image(I,a,-.078,1.545,.080,.5); t=f.back()
HM=[(pos.copy(),UV.copy(),np.vstack([G['body'],G['hat']]),t)]; cv2.imwrite(O+'wehrmacht_soldier_uniform.png',t)
# ---- long coat, snow off ----
use('coat'); W=tex(C+'offw/officer_dif.rgt').astype(np.float32); L=W.mean(2)
lowr=box(0,0,772,455); e=cv2.erode(cv2.medianBlur(np.clip(L,0,255).astype(np.uint8),5),np.ones((9,9),np.uint8)).astype(np.float32); md=cv2.medianBlur(np.clip(L,0,90).astype(np.uint8),31).astype(np.float32); fo=cv2.GaussianBlur(md,(0,0),7,sigmaY=48); big=cv2.GaussianBlur(md,(0,0),60,sigmaY=60); rel=np.clip(1+.75*(fo/(big+8)-.93),.74,1.28)
seam=np.zeros((1024,1024),np.float32)
for pts in ([(47,0),(46,372)],[(368,0),(370,374)],[(148,0),(148,455)],[(470,300),(484,455)],[(576,0),(577,458)],[(690,300),(676,455)]): cv2.polylines(seam,[np.int32(pts)],False,-.42,2,cv2.LINE_AA)
seam=cv2.GaussianBlur(seam,(0,0),1.1); seam-=.25*np.roll(seam,3,1)
rng=np.random.default_rng(2); no=lambda q:cv2.GaussianBlur(rng.normal(0,1,(1024,1024)).astype(np.float32),(0,0),q)*q*3.5
clo=(34*rel*(1+seam)+no(.7)*.9+no(3)*.9)[...,None]*np.array((1.,1.,1.03),np.float32)
fade=np.clip((452-yy)/110.,0,1)*lowr; snow=np.clip((L-52)/25,0,1)*lowr*(yy<380); al=np.maximum(cv2.GaussianBlur(fade.astype(np.float32),(0,0),6),snow); ed=box(18,374,126,434)|box(292,374,404,434); al=np.where(ed,np.maximum(al*.0,snow*.6),al)[...,None].astype(np.float32); al=cv2.GaussianBlur(al,(0,0),1.2)[...,None]
W=W*(1-al)+clo*al
bt=off[268:535,784:1020]
for y0 in (0,268): x0=776; h_=min(267,1024-y0); W[y0:y0+h_,x0:x0+236]=bt[:h_]
W=tint(W,box(772,0,1024,535),(26,27,29),24,.3,2.6); W=tint(W,box(345,583,408,738)|box(298,810,466,874),(24,30,38),120,.4,1.2)
LOOP=poly([(401,704),(414,704),(440,745),(468,785),(468,820),(390,817),(392,760)])
SCARF=cv2.dilate(((W[...,2]>1.5*W[...,0])&(W[...,2]>45)&(box(156,650,268,794)|box(500,760,632,800)|box(0,733,80,814))).astype(np.uint8),np.ones((5,5),np.uint8))>0
BTN=np.zeros((1024,1024),np.uint8)
for q in ((167,434),(254,434),(166,500),(254,500),(157,561),(262,561),(146,628),(274,628),(982,652),(982,899)): cv2.circle(BTN,q,7,1,-1)
def coat(col,ref,cap_src,capcol,lapel,neck,met,out,wool):
    global pos
    use('coat'); t=W.copy(); body=(box(0,0,772,860)|box(690,535,1024,1024))&~box(0,750,158,952)&~LOOP&~box(158,790,300,935)&~SCARF; H,S,V=hsv(t); btn=(BTN>0)|cv2.dilate((box(176,456,240,494)&(V>60)).astype(np.uint8),np.ones((3,3),np.uint8))>0; belt=(box(0,452,768,496)&(t[...,0]>1.05*t[...,2])|box(4,464,770,486))&~btn
    if wool: t=t+(no(.6)*1.3)[...,None]*body[...,None]
    t=tint(t,body&~btn&~belt,col,ref,.55 if wool else .25,1.55 if wool else 2.); t=tint(t,belt,LB if met==GOLD else (18,18,20),26,.5,1.8); t=tint(t,box(0,750,158,950)|LOOP,LB if met==GOLD else (20,20,22),24,.4,2.6); t=tint(t,btn,met,125,.3,1.4)
    t=tint(t,SCARF,neck,95,.35,1.3)
    # cap from the matching peaked-cap texture
    M=np.float32([[1,0,66],[0,1,3]]); cs=cv2.warpAffine(cap_src,M,(1024,1024),borderMode=cv2.BORDER_REPLICATE).astype(np.float32); cm=soft(box(103,866,706,1024)&~box(103,866,247,937)&~box(560,866,706,945),1.); t=t*(1-cm)+cs*cm
    t=tint(t,(xx-226)**2+(yy-860)**2<76**2,capcol,42,.4,1.8)
    t=np.clip(t,0,255); f=Front(t,G['lod0_body'],-.2,.2,1.1,1.8,3000)
    nk=f.mask([(-.070,1.80),(.075,1.80),(.075,1.70),(.028,1.60),(.010,1.572),(-.052,1.665),(-.070,1.70)]); org=f.mask([(-.085,1.80),(.085,1.80),(.085,1.69),(.03,1.59),(.010,1.565),(-.06,1.66),(-.085,1.69)])*(cv2.GaussianBlur(f.o,(0,0),1)[...,2]>1.45*cv2.GaussianBlur(f.o,(0,0),1)[...,0]).astype(np.float32); org=cv2.morphologyEx(org,cv2.MORPH_CLOSE,np.ones((15,15),np.uint8)); nk=cv2.GaussianBlur(np.maximum(org,0),(0,0),2)
    sh=np.clip(cv2.GaussianBlur(f.o.mean(2),(0,0),6)/95,.55,1.2)[...,None]; org=cv2.dilate(org,np.ones((7,7),np.uint8)); f.put(nk,np.array(neck,np.float32)*sh)
    f.put(nk*0,(0,0,0)); inn=lambda m:m*nk
    if lapel is not None:
        r1=[(-.168,1.622),(-.075,1.668),(-.062,1.672),(.008,1.575),(-.015,1.522)]; r2=[(.008,1.575),(.085,1.672),(.168,1.622),(.145,1.575),(.060,1.500),(-.005,1.440),(-.062,1.385),(-.045,1.470),(-.015,1.530)]
        kk=np.clip(f.o.mean(2)/48,.45,1.25)[...,None]
        for r in (r1,r2): m=cv2.GaussianBlur(f.mask(r),(0,0),1.5)*(1-nk); f.put(m,np.array(lapel[0],np.float32)*kk)
        for s in (-1,1):
            c=[(s*.066,1.725),(s*.100,1.722),(s*.182,1.655),(s*.176,1.640),(s*.085,1.674),(s*.060,1.668)]; m=cv2.GaussianBlur(f.mask(c),(0,0),1.5)*(1-nk); f.put(m,np.array(lapel[1],np.float32)*kk)
    if met==GOLD:
        for s in (-1,1): f.put(inn(f.mask([(s*.058,1.690),(s*.012,1.676),(s*.004,1.625),(s*.030,1.640)])),(34,44,28)); f.put(inn(f.mask([(s*.046,1.683),(s*.016,1.672),(s*.013,1.645),(s*.034,1.655)])),(36,24,150)); f.line([(s*.040,1.676),(s*.018,1.655)],.0045,(70,175,222))
        cross(f,.004,1.615,.017)
    else:
        for s in (-1,1): f.put(inn(f.mask([(s*.062,1.700),(s*.004,1.686),(s*.030,1.632),(s*.052,1.655)])),(120,150,168)); f.line([(s*.004,1.684),(s*.030,1.634)],.003,(62,84,98))
        f.put(inn(f.mask([(-.012,1.688),(.014,1.688),(.010,1.664),(.022,1.60),(.008,1.565),(-.010,1.60),(-.008,1.664)])),(22,21,21)); f.line([(-.008,1.664),(.010,1.664)],.0025,(6,6,6))
    t=f.back()
    # collar at the back
    if lapel is not None: t=tint(t.astype(np.float32),box(486,736,650,766),lapel[1],34,.4,1.6)
    t=np.clip(t,0,255).astype(np.uint8); cv2.imwrite(O+out,t); return t
SC=coat((27,26,26),33,ss5,(27,26,26),None,(120,150,168),SILV,'ss_long_coat_uniform.png',False)
def ss_neck(t,out='ss_long_coat_uniform.png',band=True,red=False):
    """white shirt, black tie, SS collar patches and armband on the long coat"""
    global pos,UV,G
    use('officer'); o=Front(ss5,G['lod0_body'],-.2,.2,1.5,1.8,4800).c
    use('coat'); t=tint(t.astype(np.float32),SCARF,(172,176,178),60,.75,1.05)
    f=Front(np.repeat((SCARF*255).astype(np.uint8)[...,None],3,2),G['lod0_body'],-.2,.2,1.3,1.8,3000); sc=cv2.GaussianBlur(np.clip(f.c[...,0]/255,0,1),(0,0),1.5)
    f=Front(t,G['lod0_body'],-.2,.2,1.3,1.8,3000); sh=np.clip(.75+.25*cv2.GaussianBlur(f.o.mean(2),(0,0),9)/150,.8,1.)[...,None]
    f.put(sc,np.array((172,176,178),np.float32)*sh); P=lambda p:f.mask(p)*sc
    for d in (-1,1):                                                     # shirt collar points
        ln=np.zeros((f.H,f.W),np.uint8); cv2.polylines(ln,[np.int32(f.px([(.002+d*.010,1.682),(.002+d*.034,1.632),(.002+d*.062,1.668)]))],False,255,5,cv2.LINE_AA); f.put(cv2.GaussianBlur(ln/255.,(0,0),2.5).astype(np.float32)*sc*.8,(98,102,104))
    f.put(P([(-.013,1.70),(.017,1.70),(.013,1.660),(-.009,1.660)]),(30,29,29)); f.put(P([(-.009,1.660),(.013,1.660),(.024,1.60),(.020,1.56),(-.014,1.56),(-.018,1.60)]),(22,21,21)); f.line([(-.009,1.660),(.013,1.660)],.0028,(5,5,5))
    cl=f.o[int(.235*3000):int(.275*3000),int(.055*3000):int(.115*3000)]; cl=np.tile(np.vstack([np.hstack([cl,cl[:,::-1]]),np.hstack([cl,cl[:,::-1]])[::-1]]),(12,8,1))[:f.H,:f.W]
    for d,src in ((-1,[(232,310),(341,275),(367,396),(234,428)]),(1,[(619,270),(729,307),(729,427),(596,396)])):
        q=[(-.186,1.648),(-.120,1.690),(-.079,1.708),(-.069,1.680),(-.046,1.630),(-.112,1.602),(-.150,1.628),(-.172,1.634)]; m=cv2.GaussianBlur(f.mask([(d*-x,y) for x,y in q]),(0,0),3)*(1-sc); f.put(m,cl)
        e=[(d*.046,1.630),(d*.110,1.603),(d*.150,1.650)]; f.line([(x,y-.003) for x,y in e],.004,(8,8,8)); f.line(e,.0028,(66,64,64))
        dst=[(-.130,1.684),(-.076,1.703),(-.060,1.646),(-.121,1.625)] if d<0 else [(.076,1.703),(.130,1.684),(.121,1.625),(.060,1.646)]
        M=cv2.getPerspectiveTransform(np.float32(src)*2,np.float32(f.px(dst))); I=cv2.warpPerspective(cv2.GaussianBlur(o,(0,0),.8),M,(f.W,f.H),flags=cv2.INTER_AREA); 
        if red: f.put(f.mask(dst),(40,130,180)); c_=np.mean(dst,0); f.put(f.mask([tuple(c_+(np.array(p)-c_)*.82) for p in dst]),(34,24,140))
        else: f.put(f.mask(dst),np.minimum(I,205))
    t=f.back(); cv2.imwrite('/tmp/base1.png',t)
    if not band: cv2.imwrite(O+out,t); return t
    c=open('armband.py').read().split("\n",1)[1] if open('armband.py').read().startswith('exec') else open('armband.py').read()
    c=c.replace("exec(open('/work/asset/render.py').read())","").replace("UV[f,0].min()>.64 and UV[f,1].min()>.78","UV[f,0].min()>.66 and UV[f,1].min()>.52")
    ns=dict(pos=pos,UV=UV,G=G,np=np,cv2=cv2,sh_s=-.014); exec(c,ns); t=np.clip(ns['res'],0,255).astype(np.uint8); cv2.imwrite(O+out,t); return t
SC=ss_neck(SC)
GC=coat((58,67,58),34,GEN,(58,66,57),((24,19,98),(24,34,20)),(44,52,44),GOLD,'general_long_coat_uniform.png',True)
cv2.imwrite(O+'sa_uniform.png',SA); cv2.imwrite('sa_v2.png',SA); cv2.imwrite(O+'wehrmacht_general_uniform.png',GEN); cv2.imwrite('general_v2.png',GEN); cv2.imwrite('ss_coat_v1.png',SC); cv2.imwrite('general_coat_v1.png',GC); cv2.imwrite('soldier_v1.png',t)
def soldier(TU,TR,out):
    use('hmg'); t=tex(C+'hmg/hmg_dif.rgt').astype(np.float32); h,s,v=hsv(t); leather=(t[...,0]>1.12*t[...,1])&box(0,380,345,1024)
    red=((h<9)|(h>172))&(s>150)&(v>60)&box(0,400,95,720); t=tint(t,cv2.dilate(red.astype(np.uint8),np.ones((2,2),np.uint8))>0,(196,200,202),75,.5,1.2,.5)
    yel=(h>14)&(h<32)&(s>70)&(v>95)&box(30,430,95,700); t=tint(t,yel,(186,190,192),140,.4,1.3,.5)
    belt=box(300,390,340,1012)&(v<95); n_,lb_,st_,_=cv2.connectedComponentsWithStats(cv2.morphologyEx(leather.astype(np.uint8),cv2.MORPH_OPEN,np.ones((5,5),np.uint8))); leather=cv2.dilate(np.isin(lb_,[i for i in range(1,n_) if st_[i,4]>500]).astype(np.uint8),np.ones((5,5),np.uint8))>0; leather&=(box(0,395,305,480)|box(0,635,305,712)|box(0,760,305,990)); o0=t.copy()
    t=tint(t,(leather|belt)&(v<130),(30,31,34),42,.3,2.4)
    t=tint(t,box(0,0,574,383),TR,44,.45,1.6,.8)                                       # stone-brown trousers
    grn=~leather&~belt&~red&~yel&(v<112)&~(o0[...,2]>1.12*o0[...,1])&~box(300,388,342,1012)&~box(0,0,580,385)&~box(690,265,1000,760); t=tint(t,grn,TU,46,.35,1.7,.7)
    t=tint(t,box(705,268,1024,506)|box(698,512,1024,752),(26,28,31),44,.25,2.4)
    f=Front(t,G['body'],-.2,.2,1.3,1.8,3000)
    use('officer'); o=Front(ss5,G['lod0_body'],-.2,.2,1.5,1.8,4800).c; use('hmg')
    for d,src in ((-1,[(232,310),(341,275),(367,396),(234,428)]),(1,[(619,270),(729,307),(729,427),(596,396)])):
        dst=[(-.094,1.704),(-.050,1.694),(-.036,1.664),(-.074,1.641)] if d<0 else [(.050,1.694),(.094,1.704),(.074,1.641),(.036,1.664)]
        q=[(-.104,1.735),(-.070,1.735),(-.012,1.676),(-.068,1.634),(-.100,1.690)]; f.put(cv2.GaussianBlur(f.mask([(d*-x,y) for x,y in q]),(0,0),2),np.array(TU,np.float32)*.8)
        M=cv2.getPerspectiveTransform(np.float32(src)*2,np.float32(f.px(dst))); I=cv2.warpPerspective(cv2.GaussianBlur(o,(0,0),.8),M,(f.W,f.H),flags=cv2.INTER_AREA); f.put(f.mask(dst),np.minimum(I,205))
    t=f.back(); cv2.imwrite(O+out,t); return t

GR=(64,64,62)
f=Front(np.zeros((1024,1024,3),np.uint8),(use('officer'),G['lod0_body'])[1],-.2,.2,1.5,1.8,3000); pq=lambda L:[(x/2400-.2,1.8-y/2400) for x,y in L]
for q in ([(228,305),(344,270),(371,398),(230,432)],[(615,266),(733,303),(733,431),(592,400)],[(300,90),(660,90),(640,170),(590,400),(500,560),(455,572),(400,460),(345,250)]): f.put(f.mask(pq(q)),(255,255,255))
KEEP=cv2.dilate(f.back()[...,0],np.ones((3,3),np.uint8))>90
TUN=box(0,412,704,895)&~box(0,562,704,602)|box(620,8,850,300)|box(700,8,850,324)|box(620,300,790,392)&~HOL|box(660,792,1024,1024)|box(945,250,1024,322)|box(915,530,1000,620)
TUN&=~box(335,700,402,862)&~box(0,875,172,945); CROWN=box(37,957,640,1003)|box(700,388,786,570)|box(935,622,1024,792)|((xx-972)**2+(yy-585)**2<46**2)
CAPM=(box(180,862,460,960)&~box(395,840,460,876))|box(36,935,640,1024)|box(705,390,786,570)|box(937,622,1024,790)
def cloth(t,m,col,s_=.8):
    V=t.max(2); q=m&(V<92); L_=cv2.GaussianBlur(t.mean(2),(0,0),.7); return tint(t,q,col,max(8.,np.median(L_[q])),.45,1.9,s_)
# ---- GRAY: SS officer / long coat / soldier
g=ss5.astype(np.float32); m=box(660,792,1024,1024); mm=soft(m,1.); sl=GEN.astype(np.float32).mean(2,keepdims=True).repeat(3,2); sl=(sl*.5+no(.8)[...,None]*2.6+no(1.6)[...,None]*1.2); g=g*(1-mm)+sl*mm
g=cloth(g,TUN&~KEEP&~HOL,GR); g=cloth(g,box(0,0,618,412),(58,59,58)); g=cloth(g,CROWN,GR); GO=np.clip(g,0,255).astype(np.uint8); cv2.imwrite(O+'ss_gray_officer_uniform.png',GO)
Gc=ss_neck(coat(GR,34,GO,GR,None,(60,60,60),SILV,'ss_gray_long_coat_uniform.png',True),'ss_gray_long_coat_uniform.png',False)
GS=soldier((60,61,59),(54,55,55),'ss_gray_soldier_uniform.png')
# ---- BROWN: SA man / SA leader / SA leader long coat
BR=(36,66,92); use('officer')
c=GEN.astype(np.float32); c=cloth(c,CROWN,BR); c=tint(c,box(300,925,420,960)&False,BR,40); mm=soft(CAPM,.8); a=SA.astype(np.float32)*(1-mm)+c*mm
f=Front(a,G['lod0_body'],-.2,.2,1.5,1.8,3000)
for d in (-1,1):
    dst=[(d*x,y) for x,y in ((.040,1.690),(.080,1.698),(.072,1.664),(.049,1.647))]; f.put(f.mask(dst),(40,130,180)); c_=np.mean(dst,0); f.put(f.mask([tuple(c_+(np.array(p)-c_)*.80) for p in dst]),(34,24,140))
SL=f.back(); cv2.imwrite(O+'sa_leader_uniform.png',SL)
Bc=ss_neck(coat((34,62,86),34,SL,BR,((26,66,98),(34,62,86)),(36,60,84),GOLD,'sa_leader_long_coat_uniform.png',True),'sa_leader_long_coat_uniform.png',True,True)
# ---- GREEN: Wehrmacht officer (silver, no red)
use('officer'); g=GEN.astype(np.float32); h_,s__,v_=hsv(g); mm=soft(box(0,0,618,412),.6); g=g*(1-mm)+ss5.astype(np.float32)*mm; g=cloth(g,box(0,0,618,412),(56,64,66))
rd=((h_<7)|(h_>170))&(s__>120)&(v_>45)&~box(0,0,618,412); rd=cv2.dilate(rd.astype(np.uint8),np.ones((3,3),np.uint8))>0; med=box(228,746,292,768)
g=tint(g,rd&~med&box(100,790,270,900),(30,42,26),60,.6,1.3,.6); g=tint(g,rd&~med&~box(100,790,270,900),(56,64,56),60,.6,1.25,.6)
gd=(h_>12)&(h_<32)&(s__>85)&(v_>70)&~box(330,760,402,862)&~box(0,875,172,945)&~HOL&~box(0,562,160,604)&~box(220,562,704,604); g=tint(g,cv2.dilate(gd.astype(np.uint8),np.ones((2,2),np.uint8))>0,SILV,150,.3,1.3,.5)
g=tint(g,(box(0,564,704,604)&~box(160,558,220,604))|HOL,(22,23,25),45,.4,1.6); f=Front(np.clip(g,0,255),G['lod0_body'],-.2,.2,1.5,1.8,3000)
for d in (-1,1):
    Q=lambda L:[(d*x,y) for x,y in L]; f.put(cv2.GaussianBlur(f.mask(Q([(.018,1.706),(.060,1.742),(.098,1.712),(.090,1.662),(.048,1.625),(.026,1.660)])),(0,0),2)*(f.o.mean(2)>4),(30,42,26))
    for k_ in (0,.017): f.line(Q([(.034+k_,1.662+k_*.45),(.056+k_,1.700+k_*.45)]),.0085,(186,190,192)); f.line(Q([(.034+k_,1.662+k_*.45),(.056+k_,1.700+k_*.45)]),.0022,(40,54,38))
WO=f.back(); cv2.imwrite(O+'wehrmacht_officer_uniform.png',WO)
# ---- layout ----
import mkasset as mk
exec(open('headview.py').read().split("HD=heads()")[0].split("bpos,")[1].split('\n',1)[1]); HD=heads()
def huv(V): B=V[:,-4:].astype(float); return np.stack([B[:,2]/256+(B[:,3]%32)/8192,B[:,1]/256+(B[:,0]%32)/8192],1)
def ball(c,r=.0125):
    P=[];U=[];T=[]; n=20
    for i in range(n+1):
        for j in range(n+1):
            a=np.pi*i/n; b=2*np.pi*j/n; P.append([c[0]+r*np.sin(a)*np.cos(b),c[1]+r*np.sin(a)*np.sin(b),c[2]+r*np.cos(a)]); U.append([.5+.5*np.sin(a/2)*np.cos(b),.5+.5*np.sin(a/2)*np.sin(b)])
    for i in range(n):
        for j in range(n): q=i*(n+1)+j; T+= [[q,q+1,q+n+2],[q,q+n+2,q+n+1]]
    im=np.full((128,128,3),(92,98,104),np.uint8); cv2.circle(im,(64,64),30,(48,58,68),-1,cv2.LINE_AA); cv2.circle(im,(64,64),13,(8,8,8),-1,cv2.LINE_AA); return np.array(P,np.float32),np.array(U),np.array(T),im
def head(n):
    ix,V,_=HD['base_head_'+n]; p=V[:,:12].copy().view('<f4'); u=huv(V); r=[(p,u,ix.astype(int),tex('/work/asset/head/base_head_%s_dif.rgt'%n))]
    for ex in (.372,.488):
        d=np.hypot(u[:,0]-ex,(u[:,1]-.53)); k=d<.03; c=p[k].mean(0); r.append(ball((c[0],c[1],p[k][:,2].max()-.0158)))
    return r
hands_=[]
for n,gg,P_,u_,st,el in load(C+'volksgrenadier/volksgrenadier.rgm')[0]:
    if n=='Hands': hands_=[(P_,u_,gg[0][1].astype(int),np.full((8,8,3),(88,112,150),np.uint8))]
def man(m,t,parts,h):
    use(m); return [(pos.copy(),UV.copy(),np.vstack([G[x] for x in parts]),t)]+head(h)+hands_
B=['lod0_body','lod0_accessory_01']; H_=['lod0_hat']; hm=HM[0][3]
S={'Green uniforms - Ostheer':[('GENERAL',man('officer',GEN,B+H_,'01')),('GENERAL COAT',man('coat',GC,B+H_,'01')),('OFFICER',man('officer',WO,B+H_,'05')),('SOLDIER',man('hmg',hm,['body','hat'],'09'))],
 'Gray uniforms - OKW':[('SS OFFICER',man('officer',GO,B+H_,'05')),('SS LONG COAT',man('coat',Gc,B+H_,'09')),('SS SOLDIER',man('hmg',GS,['body','hat'],'01'))],
 'Brown uniforms - OKW':[('SA LEADER',man('officer',SL,B+H_,'09')),('SA LONG COAT',man('coat',Bc,B+H_,'01')),('SA MAN',man('officer',SA,B,'05'))],
 'Black uniforms - OKW':[('SS OFFICER',man('officer',ss5,B+H_,'05')),('SS LONG COAT',man('coat',SC,B+H_,'09'))]}
def lab(im,s): return cv2.putText(im,s,(14,34),cv2.FONT_HERSHEY_SIMPLEX,.75,(255,255,255),2,cv2.LINE_AA)
for k,ms in S.items(): cv2.imwrite(O+k+'.png',np.hstack([np.vstack([lab(render(m,0,940,620),n),lab(render(m,150,640,620),'BACK'),render(m,14,620,620,1.33,2.04)]) for n,m in ms]))
