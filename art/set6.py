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
TRG=poly([(424,686),(506,686),(506,739),(430,741)]); W=np.where(TRG[...,None],np.roll(W,-130,1),W)
LOOP=poly([(401,704),(414,704),(440,745),(468,785),(468,820),(390,817),(392,760)])&~TRG
SCARF=cv2.dilate(((W[...,2]>1.5*W[...,0])&(W[...,2]>45)&(box(156,650,268,794)|box(500,760,632,800)|box(0,733,80,814))).astype(np.uint8),np.ones((5,5),np.uint8))>0
BTN=np.zeros((1024,1024),np.uint8)
for q in ((167,434),(254,434),(166,500),(254,500),(157,561),(262,561),(146,628),(274,628),(982,652),(982,899)): cv2.circle(BTN,q,7,1,-1)
def coat(col,ref,cap_src,capcol,lapel,neck,met,out,wool):
    global pos
    use('coat'); t=W.copy(); body=(box(0,0,772,860)|box(690,535,1024,1024)|box(652,840,704,912))&~box(0,750,158,952)&~LOOP&~box(158,790,300,935)&~SCARF; H,S,V=hsv(t); btn=(BTN>0)|cv2.dilate((box(176,456,240,494)&(V>60)).astype(np.uint8),np.ones((3,3),np.uint8))>0; belt=(box(0,452,768,496)&(t[...,0]>1.05*t[...,2])|box(4,464,770,486))&~btn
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
    else:
        for s in (-1,1): f.put(inn(f.mask([(s*.062,1.700),(s*.004,1.686),(s*.030,1.632),(s*.052,1.655)])),(120,150,168)); f.line([(s*.004,1.684),(s*.030,1.634)],.003,(62,84,98))
        f.put(inn(f.mask([(-.012,1.688),(.014,1.688),(.010,1.664),(.022,1.60),(.008,1.565),(-.010,1.60),(-.008,1.664)])),(22,21,21)); f.line([(-.008,1.664),(.010,1.664)],.0025,(6,6,6))
    t=f.back()
    # collar at the back
    if lapel is not None: t=tint(t.astype(np.float32),box(486,736,650,766),lapel[1],34,.4,1.6)
    t=np.clip(t,0,255).astype(np.uint8); cv2.imwrite(O+out,t); return t
SC=coat((27,26,26),33,ss5,(27,26,26),None,(120,150,168),SILV,'ss_long_coat_uniform.png',False)
def gen_neck(t):
    use('coat'); t=tint(t.astype(np.float32),SCARF,(50,58,50),95,.5,1.2); f=Front(np.repeat((SCARF*255).astype(np.uint8)[...,None],3,2),G['lod0_body'],-.2,.2,1.3,1.8,3000); sc=cv2.GaussianBlur(np.clip(f.c[...,0]/255,0,1),(0,0),1.5)
    f=Front(t,G['lod0_body'],-.2,.2,1.3,1.8,3000); X0=.003; f.put(sc,(52,60,52))
    for d in (-1,1):
        Q=lambda L:[(X0+d*x,y) for x,y in L]; f.put(f.mask(Q([(.003,1.690),(.075,1.735),(.075,1.690),(.036,1.628),(.018,1.645)]))*sc,(28,38,23)); c_=np.array([(.013,1.688),(.047,1.706),(.052,1.672),(.030,1.644)]); f.put(f.mask(Q(c_))*sc,(34,24,140))
        for k_ in (-.0055,.0055): ln=np.zeros((f.H,f.W),np.uint8); cv2.polylines(ln,[np.int32(f.px(Q([(.024+k_,1.688+k_*.5),(.036+k_,1.658+k_*.5)])))],False,255,14,cv2.LINE_AA); f.put(ln/255.*sc,(60,165,212))
    medal(f,X0,1.622,.046,.95); return f.back()
def ss_neck(t,out='ss_long_coat_uniform.png',band=True,red=False,pipe=(66,64,64),src_=None):
    """white shirt, black tie, SS collar patches and armband on the long coat"""
    global pos,UV,G
    use('officer'); o=Front(ss5 if src_ is None else src_,G['lod0_body'],-.2,.2,1.5,1.8,4800).c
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
        e=[(d*.046,1.630),(d*.110,1.603),(d*.150,1.650)]; f.line([(x,y-.003) for x,y in e],.004,(8,8,8)); f.line(e,.0028,pipe)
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
GC=coat((58,67,58),34,GEN,(58,66,57),((24,19,98),(24,34,20)),(44,52,44),GOLD,'general_long_coat_uniform.png',True); GC=gen_neck(GC); cv2.imwrite(O+'general_long_coat_uniform.png',GC)
cv2.imwrite(O+'sa_uniform.png',SA); cv2.imwrite('sa_v2.png',SA); cv2.imwrite(O+'wehrmacht_general_uniform.png',GEN); cv2.imwrite('general_v2.png',GEN); cv2.imwrite('ss_coat_v1.png',SC); cv2.imwrite('general_coat_v1.png',GC); cv2.imwrite('soldier_v1.png',t)
def soldier(TU,TR,out,LE=(30,31,34),lo_=.3,hi_=2.4,rp=False,bt=(26,28,31)):
    use('hmg'); t=tex(C+'hmg/hmg_dif.rgt').astype(np.float32); h,s,v=hsv(t); leather=(t[...,0]>1.12*t[...,1])&box(0,380,345,1024)
    red=((h<9)|(h>172))&(s>150)&(v>60)&box(0,400,95,720); t=tint(t,cv2.dilate(red.astype(np.uint8),np.ones((2,2),np.uint8))>0,(196,200,202),75,.5,1.2,.5)
    yel=(h>14)&(h<32)&(s>70)&(v>95)&box(30,430,95,700); t=tint(t,yel,(186,190,192),140,.4,1.3,.5)
    belt=box(300,390,340,1012)&(v<95); n_,lb_,st_,_=cv2.connectedComponentsWithStats(cv2.morphologyEx(leather.astype(np.uint8),cv2.MORPH_OPEN,np.ones((5,5),np.uint8))); leather=cv2.dilate(np.isin(lb_,[i for i in range(1,n_) if st_[i,4]>500]).astype(np.uint8),np.ones((5,5),np.uint8))>0; leather&=(box(0,395,305,480)|box(0,635,305,712)|box(0,760,305,990)); o0=t.copy()
    
    if min(LE)>120:
        w0=((t[...,0]>1.04*t[...,1])&(v<140)&(box(0,395,305,480)|box(0,635,305,712)|box(0,755,305,990))).astype(np.uint8); w0=cv2.morphologyEx(cv2.morphologyEx(w0,cv2.MORPH_OPEN,np.ones((3,3),np.uint8)),cv2.MORPH_CLOSE,np.ones((9,9),np.uint8)); n_,lb_,st_,_=cv2.connectedComponentsWithStats(w0); leather=np.isin(lb_,[k_ for k_ in range(1,n_) if st_[k_,4]>220]); belt=box(303,392,341,1010)&~box(303,535,341,585)
        kk=np.clip(.86+.14*cv2.GaussianBlur(t.mean(2),(0,0),1.5)/30,.86,1.03)[...,None]; mm=soft(leather|belt,.8); t=t*(1-mm)+np.array(LE,np.float32)*kk*mm
    else: t=tint(t,(leather|belt)&(v<130),LE,42,lo_,hi_)
   
    t=tint(t,box(0,0,574,383),TR,44,.45,1.6,.8)                                       # stone-brown trousers
    grn=~leather&~belt&~red&~yel&(v<112)&~(o0[...,2]>1.12*o0[...,1])&~box(300,388,342,1012)&~box(0,0,580,385)&~box(690,265,1000,760); t=tint(t,grn,TU,46,.35,1.7,.7)
    t=tint(t,box(705,268,1024,506)|box(698,512,1024,752),bt,44,.25,2.4)
    f=Front(t,G['body'],-.2,.2,1.3,1.8,3000)
    use('officer'); o=Front(ss5,G['lod0_body'],-.2,.2,1.5,1.8,4800).c; use('hmg')
    for d,src in ((-1,[(232,310),(341,275),(367,396),(234,428)]),(1,[(619,270),(729,307),(729,427),(596,396)])):
        dst=[(-.094,1.704),(-.050,1.694),(-.036,1.664),(-.074,1.641)] if d<0 else [(.050,1.694),(.094,1.704),(.074,1.641),(.036,1.664)]
        q=[(-.104,1.735),(-.070,1.735),(-.012,1.676),(-.068,1.634),(-.100,1.690)]; f.put(cv2.GaussianBlur(f.mask([(d*-x,y) for x,y in q]),(0,0),2),np.array(TU,np.float32)*.8)
        M=cv2.getPerspectiveTransform(np.float32(src)*2,np.float32(f.px(dst))); I=cv2.warpPerspective(cv2.GaussianBlur(o,(0,0),.8),M,(f.W,f.H),flags=cv2.INTER_AREA); 
        if rp: f.put(f.mask(dst),(40,130,180)); c_=np.mean(dst,0); f.put(f.mask([tuple(c_+(np.array(p_)-c_)*.78) for p_ in dst]),(34,24,140))
        else: f.put(f.mask(dst),np.minimum(I,205))
    t=f.back(); cv2.imwrite(O+out,t); return t

GR=(64,64,62)
f=Front(np.zeros((1024,1024,3),np.uint8),(use('officer'),G['lod0_body'])[1],-.2,.2,1.5,1.8,3000); pq=lambda L:[(x/2400-.2,1.8-y/2400) for x,y in L]
for q in ([(228,305),(344,270),(371,398),(230,432)],[(615,266),(733,303),(733,431),(592,400)],[(300,90),(660,90),(640,170),(590,400),(500,560),(455,572),(400,460),(345,250)]): f.put(f.mask(pq(q)),(255,255,255))
KEEP=cv2.dilate(f.back()[...,0],np.ones((3,3),np.uint8))>90
TUN=box(0,412,704,895)&~box(0,562,704,602)|box(620,8,850,300)|box(700,8,850,324)|box(620,300,790,392)&~HOL|box(660,792,1024,1024)|box(945,250,1024,322)|box(915,530,1000,620)
TUN&=~box(262,868,462,960)&~box(335,700,402,862)&~box(0,875,172,945); CROWN=box(37,957,640,1003)|box(700,388,786,570)|box(935,622,1024,792)|((xx-972)**2+(yy-585)**2<46**2)
CAPM=(box(180,862,460,960)&~box(395,840,460,876)&~box(110,790,266,894))|box(36,935,640,1024)|box(705,390,786,570)|box(937,622,1024,790)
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
medal(f,.0,1.634,.054,.62); WO=f.back(); cv2.imwrite(O+'wehrmacht_officer_uniform.png',WO)

# ================= arm details and more OKW styles =================
import re
VP,VM=load(C+'volksgrenadier/volksgrenadier.rgm'); VU=[x for x in VP if x[0]=='Uniform'][0]; VA=[x for x in VP if x[0]=='accessories'][0]
_use=use
def use(m):
    global pos,UV,G
    if m=='volks': pos,UV,G=VU[2].copy(),VU[3].copy(),{'body':VU[1][0][1].astype(int)}
    else: _use(m)
REG={('officer',-1):(660,792,1024,1024),('officer',1):(620,0,852,394),('coat',-1):(655,770,1024,1024),('coat',1):(655,530,1024,792),('hmg',-1):(590,0,1024,285),('volks',-1):(700,300,1024,602),('volks',1):(700,0,1024,300)}
def arm3(m,sd):
    use(m); S2=2048; P3=np.full((S2,S2,3),np.nan,np.float32); x0,y0,x1,y1=REG[m,sd]; vs=set()
    for f in G['body' if m in('hmg','volks') else 'lod0_body']:
        c=UV[f].mean(0)*1024
        if not(x0<c[0]<x1 and y0<c[1]<y1) or pos[f,0].mean()*sd<.15 or pos[f,1].min()<.9: continue
        vs|=set(f); q=UV[f]*S2; a,b=np.maximum(np.floor(q.min(0)-6).astype(int),0),np.minimum(np.ceil(q.max(0)+6).astype(int),S2-1); gx,gy=np.meshgrid(np.arange(a[0],b[0]+1),np.arange(a[1],b[1]+1)); w=bary(q,gx+.5,gy+.5)
        if w is None: continue
        mn=np.minimum(np.minimum(w[0],w[1]),w[2]); k=(mn>=0)|((mn>-.3)&np.isnan(P3[gy,gx,0])); p=sum(w[i][...,None]*pos[f[i]] for i in range(3)); P3[gy[k],gx[k]]=p[k]
    return P3,pos[sorted(vs)]
def armart(t,m,sd=-1,ring=None,eag=None,band=False,chev=False,dy=0.,off=.088):
    P3,V=arm3(m,sd); big=cv2.resize(np.clip(t,0,255).astype(np.uint8),(2048,2048),interpolation=cv2.INTER_CUBIC).astype(np.float32); L=cv2.GaussianBlur(big.mean(2),(0,0),2)
    def frame(ylo,yhi):
        nr=lambda y_:V[np.abs(V[:,1]-y_)<=max(.05,np.sort(np.abs(V[:,1]-y_))[7])].mean(0); a=nr(ylo); b=nr(yhi); ax=(a-b)/np.linalg.norm(a-b); c=(a+b)/2; v=P3-c; u=(v*ax).sum(-1); R=v-u[...,None]*ax; o=np.array([float(sd),0,0]); o-=o@ax*ax; o/=np.linalg.norm(o); sde=np.cross(ax,o); th=np.arctan2((R*sde).sum(-1),(R*o).sum(-1)); rad=np.nanmedian(np.linalg.norm(R,axis=-1)[np.abs(u)<.04]); return np.nan_to_num(u,nan=9.),np.nan_to_num(th*rad,nan=9.),((V-c)@ax).max()
    def paint(al,col): 
        nonlocal big; al=np.clip(al,0,1)[...,None].astype(np.float32); big=big*(1-al)+col*al
    st=lambda u,a,b:np.clip((np.minimum(u-a,b-u))/.0011+.5,0,1)
    if ring:
        u,s_,e=frame(1.12,1.24); k=e-off; rf=np.median(L[np.abs(u-k)<.02]); sh=np.clip(L/max(rf,8),.8,1.2)[...,None]
        if ring=='white':
            paint(st(u,k-.030,k+.024),np.array((24,23,23),np.float32)*sh); wv=(1+.10*np.sin(s_*900)*np.sin(u*900))[...,None]; paint(st(u,k-.014,k+.020),np.array((150,154,157),np.float32)*sh*wv); paint(st(u,k-.026,k-.019),np.array((158,161,163),np.float32)*sh)
        else: paint(st(u,k-.018,k+.018),np.array((22,21,21),np.float32)*sh); paint(st(u,k-.0145,k-.0105)+st(u,k+.0105,k+.0145),np.array((150,154,157),np.float32)*sh)
    if eag or band or chev:
        u,s_,e=frame(1.36,1.46)
        img=lambda I,A,w,cx,cy:[cv2.remap(X.astype(np.float32),((s_-cx)/w*I.shape[1]+I.shape[1]/2).astype(np.float32),((u-cy)/w*I.shape[1]+I.shape[0]/2).astype(np.float32),cv2.INTER_LINEAR,borderValue=0) for X in (I,A)]
        if eag: I,A=eagle(eag); I=cv2.GaussianBlur(I,(0,0),3); A=cv2.GaussianBlur(A,(0,0),3); D=cv2.GaussianBlur(cv2.dilate(A,np.ones((31,31),np.uint8)),(0,0),6); _,d=img(I,D,.085,0,dy); paint(d*.8,np.array((20,20,20),np.float32)); i_,a_=img(I,A,.085,0,dy); paint(a_,i_)
        if chev:
            A=np.zeros((400,400),np.float32); cv2.polylines(A,[np.int32([(40,120),(200,290),(360,120)])],False,1.,46,cv2.LINE_AA); D=cv2.dilate(A,np.ones((29,29),np.uint8)); _,d=img(np.zeros((400,400,3)),D,.075,0,dy); paint(d,np.array((22,22,22),np.float32)); _,a_=img(np.zeros((400,400,3)),A,.075,0,dy); paint(a_,np.array((152,156,158),np.float32))
            A2=np.zeros((400,400),np.float32); cv2.polylines(A2,[np.int32([(40,120),(200,290),(360,120)])],False,1.,8,cv2.LINE_AA); _,a_=img(np.zeros((400,400,3)),A2,.075,0,dy); paint(a_,np.array((40,40,40),np.float32))
        if band:
            sh=np.clip(L/max(np.median(L[np.abs(u-dy)<.05]),8),.7,1.3)[...,None]; q_=st(u,dy-.052,dy+.052); paint(q_,np.array((38,30,158),np.float32)*(.72+.28*sh)); paint(st(u,dy-.045,dy-.039)+st(u,dy+.039,dy+.045),np.array((20,18,18),np.float32))
            B2=cv2.imread('/work/files/5bc42e9a-image.png'); cx,cy,rx,ry=650+504/3.2,890+238/3.2,114/3.2,132/3.2; dx=s_/.037; d_=(u-dy)/.037; ins=np.clip((1-np.hypot(dx,d_))*18,0,1); paint(ins,cv2.remap(B2,(cx+dx*rx*.985).astype(np.float32),(cy+d_*ry*.985).astype(np.float32),cv2.INTER_CUBIC).astype(np.float32))
    return np.clip(cv2.resize(big,(1024,1024),interpolation=cv2.INTER_AREA),0,255).astype(np.uint8)
AE=(178,182,185)
# cuff bands on the black and gray uniforms
SSo=armart(ss5,'officer',ring='white'); SSc=armart(SC,'coat',ring='white',off=.125)
GOa=armart(armart(GO,'officer',ring='white',eag=AE),'officer',1,chev=True); Gca=armart(armart(Gc,'coat',ring='white',eag=AE,off=.125),'coat',1,chev=True); GSa=armart(GS,'hmg',ring='title',eag=AE)
# SS general: silver oak leaves instead of the runes
f=Front(GOa,(use('officer'),G['lod0_body'])[1],-.2,.2,1.5,1.8,4800)
for d,src in ((-1,[(236,314),(338,280),(362,392),(238,424)]),(1,[(623,275),(725,311),(725,423),(600,393)])):
    Q=np.array([(x/2400-.2,1.8-y/2400) for x,y in src]); f.put(f.mask(Q),(168,171,173)); c_=Q.mean(0); f.put(f.mask(c_+(Q-c_)*.90),(20,20,20)); up=(Q[0]+Q[1]-Q[2]-Q[3])/2; up/=np.linalg.norm(up); rt=np.array([up[1],-up[0]]); el=lambda l,k,a,rx,ry:[tuple(c_+up*(l+np.cos(w)*ry*np.cos(a)-np.sin(w)*rx*np.sin(a))+rt*(k+np.cos(w)*ry*np.sin(a)+np.sin(w)*rx*np.cos(a))) for w in np.linspace(0,6.28,24)]
    f.line([tuple(c_-up*.018),tuple(c_+up*.012)],.0016,(172,175,177))
    for l,k,a in ((.008,0,0),(-.001,.0075,.75),(-.001,-.0075,-.75),(-.010,.0065,1.0),(-.010,-.0065,-1.0)): f.put(f.mask(el(l,k,a,.0042,.0088)),(172,175,177)); f.line([tuple(c_+up*(l-.006*np.cos(a))+rt*(k-.006*np.sin(a))),tuple(c_+up*(l+.006*np.cos(a))+rt*(k+.006*np.sin(a)))],.0009,(70,72,74))
Gg=f.back().astype(np.float32); hh,ss_,vv=hsv(Gg); Gg=tint(Gg,((hh<9)|(hh>170))&(ss_>70)&(box(30,812,110,876)|box(270,812,350,876)),(150,152,154),80,.6,1.2,.5); Gg=np.clip(Gg,0,255).astype(np.uint8)
# white summer tunic
g=ss5.astype(np.float32); m=box(660,792,1024,1024); mm=soft(m,1.); g=g*(1-mm)+(GEN.astype(np.float32).mean(2,keepdims=True).repeat(3,2)*.5)*mm; V9=g.max(2); L_=cv2.GaussianBlur(g.mean(2),(0,0),1.); bt_=cv2.dilate(cv2.morphologyEx((V9>=92).astype(np.uint8),cv2.MORPH_OPEN,np.ones((5,5),np.uint8)),np.ones((2,2),np.uint8))>0; hw_,sw_,vw_=hsv(g); bx=(box(226,744,294,770)|box(34,810,112,878)|box(268,810,352,878)); sk=bx&(((sw_>95)&(vw_>55))|(vw_>105)); sk=cv2.morphologyEx(sk.astype(np.uint8),cv2.MORPH_CLOSE,np.ones((5,5),np.uint8))>0
q=TUN&~KEEP&~HOL&~bt_&~sk; md=np.median(L_[q]); hp=np.abs(g.mean(2)-cv2.GaussianBlur(g.mean(2),(0,0),5)); k=np.clip(.70+.30*cv2.GaussianBlur(L_,(0,0),2)/md,.55,1.04)*(1-.55*np.clip(cv2.GaussianBlur(hp,(0,0),.7)/30-.12,0,1)); mq=soft(q,.7); g=g*(1-mq)+np.array((150,155,157),np.float32)*k[...,None]*mq
rg=soft(cv2.dilate((KEEP&~box(180,868,470,960)).astype(np.uint8),np.ones((5,5),np.uint8))>0,.8)*soft(~KEEP,.5); g=g*(1-.55*rg)+np.array((40,40,40),np.float32)*.55*rg
WT=armart(armart(g,'officer',band=True),'officer',ring='white')
# dark leather coat over a gray uniform
LC=armart(ss_neck(coat((43,45,45),33,GO,GR,None,(60,60,60),SILV,'x_tmp.png',False),'x_tmp.png',False),'coat',ring='title',off=.125)
# early SS: brown shirt, black trousers
z=open('sa.py').read()
for a_,b_ in (("(22,42,76)","(20,20,22)"),("(28,54,96)","(27,27,29)"),("(42,78,126)","(58,58,60)"),("(20,36,62)","(18,18,20)"),("(50,140,190)","(176,180,183)"),("(70,160,205)","(170,174,177)"),("(84,76,68)","(30,29,29)"),("(8,16,24)","(8,8,10)")): z=z.replace(a_,b_)
z=re.sub(r"cv2\.imwrite\('/work/asset/sa_v1\.png',SA\);? ?","",z); z=re.sub(r"cv2\.imwrite\(O\+'sa_uniform\.png',SA\);? ?","",z); assert "sa_v1" not in z
zn={}; exec(z,zn); e_=zn['SA'].astype(np.float32); use('officer')
kc=cloth(WO.astype(np.float32),CROWN,(27,26,26)); mm=soft(CAPM|box(937,590,1024,792),.8); e_=e_*(1-mm)+kc*mm; o=Front(ss5,G['lod0_body'],-.2,.2,1.5,1.8,4800).c; f=Front(e_,G['lod0_body'],-.2,.2,1.5,1.8,4800)
for d,src in ((-1,[(232,310),(341,275),(367,396),(234,428)]),(1,[(619,270),(729,307),(729,427),(596,396)])):
    dst=[(d*x,y) for x,y in ((.038,1.692),(.080,1.699),(.073,1.664),(.050,1.645))]; f.put(f.mask(dst),(160,164,167)); c_=np.mean(dst,0); f.put(f.mask([tuple(c_+(np.array(p)-c_)*.84) for p in dst]),(20,20,20)); f.put(f.mask([tuple(c_+np.array([np.cos(w),np.sin(w)])*.0062) for w in np.linspace(0,6.28,16)]),(170,173,175))
SAB=f.back()
# black honour guard with white leather, brown SA guard
BG=armart(armart(soldier((26,25,25),(26,25,25),'x_tmp.png',(168,171,173),.62,1.12),'hmg',band=True),'hmg',ring='title')
SG=armart(soldier((34,60,84),(26,42,60),'x_tmp.png',(22,36,58),.4,2.,True,(18,28,46)),'hmg',band=True)
# double-breasted jacket with ammo pouches: SS Grenadier in gray, navy marine
VT=tex(C+'volksgrenadier/volksgrenadier_dif.rgt').astype(np.float32); VX=tex(C+'volksgrenadier/volksgrenadier_accessories_dif.rgt').astype(np.float32)
def volks(TU,TR,HE,navy=False):
    use('volks'); t=VT.copy(); hh,ss_,vv=hsv(t); Lb=cv2.GaussianBlur(t.mean(2),(0,0),1.); leg=box(0,0,592,390); boot=box(704,590,1024,1024); inn=box(446,872,540,1024)
    cl=~boot&~leg&~inn&(vv<135)&((Lb>44)|box(704,0,1024,590)|box(0,390,704,480)); t=tint(t,cl,TU,72,.45,1.6,.7); t=tint(t,leg,TR,62,.5,1.6); t=tint(t,boot,(24,25,28),42,.25,2.3); t=tint(t,inn&(vv<120),[c*.8 for c in TU],48,.5,1.5)
    if navy: t=tint(t,(vv>=135)&~inn&box(0,480,704,860),GOLD,170,.4,1.25,.5)
    f=Front(t,G['body'],-.2,.2,1.3,1.8,4800); use('officer'); o=Front(ss5,G['lod0_body'],-.2,.2,1.5,1.8,4800).c; use('volks')
    for d,src in ((-1,[(232,310),(341,275),(367,396),(234,428)]),(1,[(619,270),(729,307),(729,427),(596,396)])):
        dst=[(-.086,1.690),(-.052,1.718),(-.012,1.669),(-.045,1.642)] if d<0 else [(.060,1.718),(.094,1.690),(.053,1.642),(.020,1.669)]
        if navy: f.put(f.mask(dst),(96,44,26)); c_=np.mean(dst,0)
        else: M=cv2.getPerspectiveTransform(np.float32(src)*2,np.float32(f.px(dst))); I=cv2.warpPerspective(cv2.GaussianBlur(o,(0,0),.8),M,(f.W,f.H),flags=cv2.INTER_AREA); f.put(f.mask(dst),np.minimum(I,205))
    if navy: I,a=eagle((45,160,210)); f.image(I,a,-.098,1.470,.070,.5)
    t=f.back()
    if not navy: t=armart(t,'volks',ring='title',eag=AE)
    x=VX.copy(); y2,x2=np.mgrid[:256,:512]; hm_=(x2<198)&(y2>74); kk=np.clip(x.mean(2)/58,.3,1.7)[...,None]; mm=soft(hm_,1.); x=x*(1-mm)+np.array(HE,np.float32)*kk*mm; pc=(x2>340)&(y2<142); x=np.where(pc[...,None],np.array((24,25,28),np.float32)*np.clip(x.mean(2)/40,.4,2.2)[...,None],x)
    return t,np.clip(x,0,255).astype(np.uint8)
BTS=box(701,520,930,793)|box(786,324,1020,533)|box(852,268,980,533)
def leg(t,col,m='officer'):
    t=t.astype(np.float32); b=box(0,0,618,412) if m=='officer' else box(0,0,574,383); L_=cv2.GaussianBlur(t.mean(2),(0,0),.7); return np.clip(tint(t,b,col,float(np.median(L_[b])),.45,1.8),0,255).astype(np.uint8)
def blackboots(t): m=soft(BTS,.8); return np.clip(t.astype(np.float32)*(1-m)+GEN.astype(np.float32)*m,0,255).astype(np.uint8)
BLK=(28,27,27)
SA_db=leg(SA,(20,31,44)); SL_bb=blackboots(SL); SAn=leg(SAB,BLK)
z_=soft(CAPM|box(937,590,1024,792),.8); SAc=np.clip(SAB.astype(np.float32)*(1-z_)+SL.astype(np.float32)*z_,0,255).astype(np.uint8); SAc=leg(SAc,(26,42,60))
SGb=armart(soldier((34,60,84),(26,42,60),'x_tmp.png',(24,24,26),.4,2.,True),'hmg',band=True)
def dark(t,sold=False,col=(29,36,30)):
    t=t.astype(np.float32); m=(t[...,1]>1.045*t[...,0])&(t[...,1]>1.03*t[...,2])&(t.max(2)<118)
    if not sold: m&=~box(0,0,618,412)&~BTS&~HOL&~box(0,562,704,604)
    else: m&=~box(0,0,574,383)&~box(698,512,1024,752)&~box(705,268,1024,506)
    m=cv2.morphologyEx(m.astype(np.uint8),cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))>0; L_=t.mean(2); return np.clip(tint(t,m,col,float(np.median(L_[m])),.35,1.9,.6),0,255).astype(np.uint8)
hm=HM[0][3]; WOd=leg(dark(WO),(45,45,44)); HSd=leg(dark(hm,True),(47,47,46),'hmg'); GENd=dark(GEN).astype(np.float32); GENd=np.clip(tint(GENd,BTS,(17,28,46),24,.35,3.),0,255).astype(np.uint8)
Ggb=leg(Gg,BLK); GOb=leg(GOa,BLK); GSb=leg(GSa,BLK,'hmg')

# ---- green SS (Waffen-SS): dark green collar, SS patches, eagle on the sleeve
def sspatch(f,dsts,leaf=False):
    P0,U0,G0=pos.copy(),UV.copy(),dict(G)
    return P0,U0,G0
_m=(pos.copy(),UV.copy(),dict(G)); use('officer'); OA=Front(ss5,G['lod0_body'],-.2,.2,1.5,1.8,4800).c; OG=Front(Gg,G['lod0_body'],-.2,.2,1.5,1.8,4800).c
SRC=[(-1,[(232,310),(341,275),(367,396),(234,428)]),(1,[(619,270),(729,307),(729,427),(596,396)])]
def patches(f,o,dl,mir=0.):
    for d,src in SRC:
        dst=dl if d<0 else [(mir-dl[k][0],dl[k][1]) for k in (1,0,3,2)]; M=cv2.getPerspectiveTransform(np.float32(src)*2,np.float32(f.px(dst))); I=cv2.warpPerspective(cv2.GaussianBlur(o,(0,0),.8),M,(f.W,f.H),flags=cv2.INTER_AREA); f.put(f.mask(dst),np.minimum(I,205))
SG_=(30,38,33); use('officer'); g=WO.astype(np.float32); eb=soft(cv2.dilate(box(98,752,156,796).astype(np.uint8),np.ones((3,3),np.uint8))>0,2); g=g*(1-eb)+np.roll(g,-370,1)*eb
mm=soft(CAPM|box(937,590,1024,792),.8); g=g*(1-mm)+GO.astype(np.float32)*mm; g=cloth(g,CROWN,SG_); m=TUN&~HOL&(g[...,1]>g[...,0]*1.03)&(g.max(2)<112); g=tint(g,m,(25,32,27),float(np.median(g.mean(2)[m])),.45,1.8,.6); g=leg(g,(32,38,34)).astype(np.float32)
f=Front(g,G['lod0_body'],-.2,.2,1.5,1.8,4800)
for d in (-1,1): f.put(cv2.GaussianBlur(f.mask([(d*x,y) for x,y in [(.018,1.706),(.060,1.745),(.100,1.712),(.092,1.660),(.048,1.622),(.026,1.660)]]),(0,0),2)*(f.o.mean(2)>4),(17,23,15))
patches(f,OA,[(-.094,1.713),(-.047,1.702),(-.036,1.660),(-.074,1.645)]); medal(f,.0,1.634,.054,.62); VO=armart(f.back(),'officer',ring='title',eag=AE)
VC=coat(SG_,34,VO,SG_,((92,98,100),(17,23,15)),(28,35,30),SILV,'x_tmp.png',True); use('coat'); t=tint(VC.astype(np.float32),SCARF,(28,35,30),95,.5,1.2); f=Front(np.repeat((SCARF*255).astype(np.uint8)[...,None],3,2),G['lod0_body'],-.2,.2,1.3,1.8,3000); sc=cv2.GaussianBlur(np.clip(f.c[...,0]/255,0,1),(0,0),1.5)
f=Front(t,G['lod0_body'],-.2,.2,1.3,1.8,4800); sc=cv2.resize(sc,(f.W,f.H)); f.put(sc,(28,35,30)); X0=.003
for d in (-1,1): f.put(f.mask([(X0+d*x,y) for x,y in [(.003,1.690),(.075,1.735),(.075,1.690),(.036,1.628),(.018,1.645)]])*sc,(17,23,15))
patches(f,OG,[(-.056,1.712),(-.014,1.692),(-.017,1.654),(-.052,1.672)],.006); medal(f,X0,1.622,.046,.95); VC=armart(f.back(),'coat',ring='title',eag=AE,off=.125)
VS=armart(soldier((28,36,31),(31,37,33),'x_tmp.png'),'hmg',ring='title',eag=AE)
for n_,t_ in (('ss_green_officer',VO),('ss_green_general_coat',VC),('ss_green_soldier',VS)): cv2.imwrite('/work/asset/final_%s.png'%n_,t_)

# ================= small differences inside a squad =================
def brownshirt(t,m):
    use(m); t=t.astype(np.float32); h_,s_,v_=hsv(t)
    if m=='officer':
        f=Front(np.zeros((1024,1024,3),np.uint8),G['lod0_body'],-.2,.2,1.5,1.8,3000); f.put(f.mask(pq([(300,90),(660,90),(640,170),(588,390),(500,560),(455,572),(402,450),(350,250)])),(255,255,255)); z=f.back()[...,0]>110
    else: z=SCARF
    q=z&(v_>88)&(s_<60); return np.clip(tint(t,q,(38,70,98),165,.45,1.2,.6),0,255).astype(np.uint8)
def straps(t,col):   # leather of the helmet soldier
    h_,s_,v_=hsv(VS.astype(np.float32)); t=t.astype(np.float32); q=(box(0,395,305,480)|box(0,635,305,712)|box(0,755,305,990)|box(303,392,341,1010)&~box(303,535,341,585))&(v_<95)&(s_<60); q=cv2.morphologyEx(q.astype(np.uint8),cv2.MORPH_OPEN,np.ones((5,5),np.uint8)); n_,lb_,st_,_c=cv2.connectedComponentsWithStats(q); q=np.isin(lb_,[k for k in range(1,n_) if st_[k,4]>260]); return np.clip(tint(t,q,col,30,.35,2.2,.7),0,255).astype(np.uint8)
def shade(t,m,k):    # washed or newer cloth
    t=t.astype(np.float32); q=soft(m,1.); return np.clip(t*(1-q)+t*np.array(k,np.float32)*q,0,255).astype(np.uint8)
z0=open('sa.py').read(); z0=re.sub(r"cv2\.imwrite\('/work/asset/sa_v1\.png',SA\);? ?","",z0); z0=re.sub(r"cv2\.imwrite\(O\+'sa_uniform\.png',SA\);? ?","",z0); assert "sa_v1" not in z0 and z0.count("medal(f,.106,1.452,.052,.75)")==1
import gc
NM_={}
def nomedal(t,code):  # same texture without the Iron Cross
    if code not in NM_:
        r=[]
        for c in (code,code.replace("medal(f,.106,1.452,.052,.75)","pass")):
            N={}; exec(c,N); r.append(N['SA'].copy()); N.clear(); del N; gc.collect()
        d=np.abs(r[0].astype(int)-r[1].astype(int)).max(2)>2; NM_[code]=(soft(cv2.dilate(d.astype(np.uint8),np.ones((5,5),np.uint8))>0,1.),r[1])
    m,b_=NM_[code]; return np.clip(t.astype(np.float32)*(1-m)+b_.astype(np.float32)*m,0,255).astype(np.uint8)
    A,B={},{}; exec(code,A); exec(code.replace("medal(f,.106,1.452,.052,.75)","pass"),B); d=np.abs(A['SA'].astype(int)-B['SA'].astype(int)).max(2)>2; m=soft(cv2.dilate(d.astype(np.uint8),np.ones((5,5),np.uint8))>0,1.); return np.clip(t.astype(np.float32)*(1-m)+B['SA'].astype(np.float32)*m,0,255).astype(np.uint8)
V={}
MID,DRK=(38,54,72),(27,38,52)
nm=nomedal(SA_db,z0); V['sa_man_a']=leg(nm,MID); V['sa_man_b']=shade(leg(nm,DRK),TUN,(.88,.88,.86)); V['sa_man_c']=leg(SA_db,(27,46,68))
V['sa_leader']=leg(SL,MID); V['sa_leader_b']=nomedal(leg(SL,DRK),z0); V['sa_black_b']=nomedal(SAn,z)
V['ss_officer_b']=brownshirt(SSo,'officer')
# black officer without the armband: the sleeve cloth comes from the gray tunic, darkened to the same black
use('officer'); t=SSo.astype(np.float32); h_,s_,v_=hsv(t); q=((s_>120)&(v_>90)&((h_<12)|(h_>168))); n_,lb_,st_,_c=cv2.connectedComponentsWithStats(cv2.morphologyEx(q.astype(np.uint8),cv2.MORPH_CLOSE,np.ones((41,41),np.uint8))); k_=1+int(np.argmax(st_[1:,4])); print('armband box',st_[k_])
q=cv2.dilate(cv2.convexHull(np.argwhere(lb_==k_)[:,::-1].astype(np.int32)) is not None and (lb_==k_).astype(np.uint8),np.ones((13,13),np.uint8))>0
rg=(cv2.dilate(q.astype(np.uint8),np.ones((61,61),np.uint8))>0)&~(cv2.dilate(q.astype(np.uint8),np.ones((9,9),np.uint8))>0)&(v_<90)
gl=GO.astype(np.float32).mean(2); k=np.median(t.mean(2)[rg])/np.median(gl[rg]); cl=np.clip(gl*k,8,70)[...,None]*np.array((1.01,1.,1.),np.float32); a_=soft(q,1.5); V['ss_officer_c']=np.clip(t*(1-a_)+cl*a_,0,255).astype(np.uint8)
def browntie(t):   # SA: brown necktie in place of the black one
    use('officer'); f=Front(np.zeros((1024,1024,3),np.uint8),G['lod0_body'],-.2,.2,1.2,1.8,3000); f.put(f.mask([(-.036,1.60),(.036,1.60),(.034,1.50),(.036,1.36),(.0,1.33),(-.036,1.36),(-.034,1.50)]),(255,255,255)); z=f.back()[...,0]>110
    t=t.astype(np.float32); h_,s_,v_=hsv(t); kn=np.zeros((1024,1024),np.uint8)
    for q3 in np.vstack([G['lod0_body'],G['lod0_accessory_01']]):   # the knot: its own pieces of cloth under the collar
        p3=pos[q3]
        c3=p3.mean(0)
        if abs(c3[0])<.055 and 1.40<c3[1]<1.70: cv2.fillPoly(kn,[(UV[q3]*1024).astype(np.int32)],1)
    kn=cv2.dilate(kn,np.ones((5,5),np.uint8))>0; q=(z&(v_<100)&(s_<95))|(kn&(t[...,0]>t[...,2]-3)&(v_<115)); q=cv2.morphologyEx(q.astype(np.uint8),cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))>0; return np.clip(tint(t,q,(26,42,66),58,.6,1.3,.7),0,255).astype(np.uint8)
# SS general: white lapels, silver piped collar with oak leaves, brown shirt, white edge down the front
t=coat((27,26,26),33,ss5,(27,26,26),((112,115,117),(27,26,26)),(120,150,168),SILV,'x_tmp.png',False)
# lapels: clean white cloth, only a trace of the folds
use('coat'); f=Front(np.zeros((1024,1024,3),np.uint8),G['lod0_body'],-.2,.2,1.1,1.8,3000); LQ_=t.astype(np.float32); hh_,sh_,vh_=hsv(LQ_)
f.put(f.mask([(-.175,1.640),(-.075,1.640),(.075,1.640),(.175,1.640),(.155,1.545),(.062,1.478),(-.062,1.372),(-.112,1.478)]),(255,255,255)); q_=(f.back()[...,0]>110)&(vh_>62)&(sh_<60)&~cv2.dilate(SCARF.astype(np.uint8),np.ones((3,3),np.uint8)).astype(bool)
q_=(cv2.morphologyEx(q_.astype(np.uint8),cv2.MORPH_CLOSE,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(21,21)))>0)&(f.back()[...,0]>110); LAP_=q_
g_=cv2.GaussianBlur(LQ_.mean(2),(0,0),2.); w_=np.clip(212+.28*(g_-g_[q_].mean()),170,238)[...,None]*np.array((.985,.995,1.),np.float32); a_=soft(q_,.8); t=np.clip(LQ_*(1-a_)+w_*a_,0,255).astype(np.uint8)
t=ss_neck(t,'x_tmp.png',True,False,(150,154,156),Gg); t=armart(t,'coat',ring='white',off=.125); use('coat'); f=Front(t,G['lod0_body'],-.2,.2,1.1,1.8,3000)
for A_ in ([(-.168,1.620),(-.015,1.520)],[(-.062,1.383),(.060,1.500),(.145,1.575),(.168,1.622)]): f.line(A_,.0035,(20,20,20))
f.line([(-.062,1.385),(-.064,1.30),(-.066,1.155)],.0045,(150,154,156)); t=f.back(); cv2.line(t,(148,0),(148,452),(150,154,156),2,cv2.LINE_AA); 
V['ss_general_coat']=brownshirt(t,'coat')
V['sa_man_b']=browntie(V['sa_man_b']); V['sa_leader']=browntie(V['sa_leader'])
def noband(t):   # sleeve without the armband: cloth folds from the gray tunic in the color of this shirt
    t=t.astype(np.float32); h_,s_,v_=hsv(t); q=(s_>130)&(v_>90)&((h_<7)|(h_>171)); q[:,:700]=False; n_,lb_,st_,_c=cv2.connectedComponentsWithStats(cv2.morphologyEx(q.astype(np.uint8),cv2.MORPH_CLOSE,np.ones((41,41),np.uint8))); k_=1+int(np.argmax(st_[1:,4])); print('band',st_[k_])
    o=(lb_==k_).astype(np.uint8); q=cv2.dilate(o,np.ones((13,13),np.uint8))>0; rg=(cv2.dilate(o,np.ones((71,71),np.uint8))>0)&~(cv2.dilate(o,np.ones((21,21),np.uint8))>0)&(v_>60)
    gl=GO.astype(np.float32).mean(2); g_=1+.55*(cv2.GaussianBlur(gl,(0,0),1.)/np.median(gl[q])-1); cl=np.clip(g_,.7,1.3)[...,None]*np.median(t[rg],0); a_=soft(q,2.); return np.clip(t*(1-a_)+cl*a_,0,255).astype(np.uint8)
def blackshirt(t):   # black shirt and black tie under the black belts
    t=t.astype(np.float32); h_,s_,v_=hsv(t); q=(h_>8)&(h_<30)&(s_>60)&(v_>28); q=cv2.morphologyEx(q.astype(np.uint8),cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))>0
    L=t.mean(2); r=np.clip(1+.9*(L/np.maximum(cv2.GaussianBlur(L,(0,0),40),20)-1),.55,1.9); cl=(27*r)[...,None]*np.array((1.02,1.,1.),np.float32); a_=soft(q,.7); return np.clip(t*(1-a_)+cl*a_,0,255).astype(np.uint8)
V['sa_man']=blackboots(V.pop('sa_man_a')); V['sa_man_b']=noband(blackboots(leg(V['sa_man_b'],BLK))); V['sa_man_c']=noband(V['sa_man_c'])
def bandcol(t,col,line,lim=0):   # the red armband in another color, same white disc
    t=t.astype(np.float32); h_,s_,v_=hsv(t); q=(s_>130)&(v_>90)&((h_<7)|(h_>171)); q[:,:lim]=False; n_,lb_,st_,_c=cv2.connectedComponentsWithStats(cv2.morphologyEx(q.astype(np.uint8),cv2.MORPH_CLOSE,np.ones((41,41),np.uint8))); o=(lb_==1+int(np.argmax(st_[1:,4]))).astype(np.uint8)
    wh=((s_<70)&(v_>120)&(o>0)).astype(np.uint8); dc=cv2.morphologyEx(cv2.copyMakeBorder(wh,60,60,60,60,0),cv2.MORPH_CLOSE,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(45,45)))[60:-60,60:-60]>0
    red=np.clip((t[...,2]-t[...,1]-12)/95,0,1); w=np.clip((t[...,1]-45)/150,0,1); sh=np.clip(t[...,2]/150,.75,1.2)[...,None]
    n=np.array(line,np.float32)*(1-red[...,None])+np.array(col,np.float32)*sh*red[...,None]; n=n*(1-w[...,None])+np.array((205,210,212),np.float32)*w[...,None]
    a_=((o>0)&~dc); a_=a_|((red>.25)&(o>0)); a_=soft(a_,.6); return np.clip(t*(1-a_)+n*a_,0,255).astype(np.uint8)
KB,KL,GY=(30,28,28),(150,154,157),(50,47,45)
V['sa_leader_b']=bandcol(blackboots(V['sa_leader_b']),KB,KL,700); V['sa_black_c']=noband(V['sa_black_b']); V['sa_allblack']=blackshirt(V['sa_black_b']); V['sa_black_b']=bandcol(V['sa_black_b'],KB,KL,700)
V['gray_officer_a']=brownshirt(GOa,'officer'); V['gray_officer_b']=leg(armart(bandcol(armart(GO,'officer',ring='white',band=True),GY,(20,19,19)),'officer',1,chev=True),BLK); V['gray_general']=brownshirt(Gg,'officer')
V['gray_man_a']=GSa; V['gray_man_b']=shade(leg(GSa,(40,40,40),'hmg'),~box(0,0,574,383)&(GSa.max(2)<150),(.90,.91,.92))
V['gray_coat_b']=brownshirt(armart(bandcol(armart(Gc,'coat',ring='white',band=True,off=.125),GY,(20,19,19)),'coat',1,chev=True),'coat'); V['leather_b']=brownshirt(LC,'coat')
V['guard_b']=armart(armart(soldier((26,25,25),(26,25,25),'x_tmp.png',(24,24,26),.4,2.2),'hmg',band=True),'hmg',ring='title')
V['green_man_b']=straps(leg(VS,(47,50,50),'hmg'),(24,34,50)); V['green_man_c']=shade(VS,~box(0,0,574,383)&(VS.max(2)<120),(1.22,1.20,1.22))
V['heer_man_a']=leg(hm,(60,62,62),'hmg'); V['heer_man_b']=straps(leg(hm,(48,60,54),'hmg'),(24,34,50)); V['heer_man_c']=shade(leg(hm,(42,50,46),'hmg'),(hm[...,1]>1.045*hm[...,0])&(hm[...,1]>1.03*hm[...,2])&(hm.max(2)<150)&~box(0,0,574,383),(.84,.85,.84))
V['heer_officer_b']=np.clip(tint(leg(WO,(50,58,52)).astype(np.float32),(box(0,564,704,604)&~box(160,558,220,604))|HOL,(26,44,72),24,.35,2.6),0,255).astype(np.uint8)
V['dark_man_b']=straps(leg(HSd,(31,38,32),'hmg'),(24,34,50)); V['dark_officer_b']=leg(WOd,(31,38,32))
for k_,v_ in V.items(): cv2.imwrite('/work/asset/final_v_%s.png'%k_,v_)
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
OF=lambda t,h,hat=True:man('officer',t,B+(H_ if hat else []),h); CO=lambda t,h:man('coat',t,B+H_,h); SO=lambda t,h:man('hmg',t,['body','hat'],h)
kind=lambda k:'c' if 'coat' in k or 'leather' in k else 'h' if 'man_' in k and not k.startswith('sa_') or 'guard' in k else 'x' if k.startswith('sa_man') else 'o'
mk_=lambda k,h:{'c':CO,'h':SO,'x':lambda t,h:OF(t,h,False),'o':OF}[kind(k)](V[k],h)
gc.collect(); K=list(V); S={'V%d'%(1+i//6):[(k.upper(),mk_(k,('05','09','01')[n%3])) for n,k in enumerate(K[i:i+6])] for i in range(0,len(K),6)}
for n_,t_ in (('ss_black_officer',SSo),('ss_black_long_coat',SSc),('ss_honor_guard',BG),('ss_white_tunic',WT),('ss_gray_general_blackpants',Ggb),('ss_gray_officer',GOa),('ss_gray_officer_blackpants',GOb),('ss_gray_long_coat',Gca),('ss_leather_coat',LC),('ss_gray_soldier_blackpants',GSb),('ss_gray_soldier',GSa),('sa_black',SAn),('sa_browncap',SAc),('sa_leader',SL),('sa_leader_blackboots',SL_bb),('sa_man_dark',SA_db),('sa_long_coat',Bc),('sa_guard',SGb),('heer_general',GEN),('heer_general_coat',GC),('heer_general_dark',GENd),('heer_officer',WO),('heer_officer_dark',WOd),('heer_soldier',hm),('heer_soldier_dark',HSd)): cv2.imwrite('/work/asset/final_%s.png'%n_,t_)
def lab(im,s): im[:46]=np.minimum(im[:46],255); return cv2.putText(im,s,(14,30),cv2.FONT_HERSHEY_SIMPLEX,.62,(255,255,255),2,cv2.LINE_AA)
from multiprocessing import Pool
def one(a): n,m=a; return np.vstack([lab(render(m,0,940,600,0,2.09),n),lab(render(m,82,640,600),'LEFT ARM'),render(m,14,600,600,1.33,2.04)])
if __name__=='__main__':
    for k,ms in S.items(): 
        with Pool(2) as p: cv2.imwrite(O+k+'.png',np.hstack(p.map(one,ms)))
    import os; os.path.exists(O+'x_tmp.png') and os.remove(O+'x_tmp.png')
