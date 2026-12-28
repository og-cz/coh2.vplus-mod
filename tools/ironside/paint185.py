"""1.8.5: paint by material. The sheet itself tells what a pixel is: painted plate has the sheet's own paint warmth, bare steel and rubber are colder, rust and wood warmer; the shape tells where tyres, canvas, wooden boxes and ammunition lie and how near the ground a plate is.
Only plate gets army paint. Steel stays steel, rubber rubber, cloth cloth, wood wood."""
import sys,re,ctypes,cv2,numpy as np; sys.path[:0]=['/work','/work/asset']
import paint184 as P0; ss,noise,load,bc1,Yc=P0.ss,P0.noise,P0.load,P0.bc1,P0.Yc; _u=ctypes.CDLL('/work/asset/uvr.so')
#   paint RGB, creases, bare edges, dust, cloudiness, fading
K=.85; hx=lambda h,k=K:tuple(round(int(h[i:i+2],16)*k) for i in(0,2,4))
V={'charcoal':((32,35,38),.40,.26,.16,.08,.08),'wgrey':((41,44,46),.38,.26,.16,.09,.10),'cool':(hx('3C444B'),.38,.28,.16,.09,.12),'medium':(hx('50575A'),.36,.24,.22,.10,.14),'faded':(hx('777D7D'),.36,.22,.26,.11,.14),'black':((44,46,48),.35,.34,.30,.10,.08),
   'dg':(hx('A39468',.70),.50,.20,.30,.10,.12),'ochre':(hx('746044',.70),.55,.24,.30,.11,.10),'earth':(hx('89764F',.70),.52,.22,.30,.11,.12),'dusty':(hx('B3A47E',.70),.46,.18,.34,.10,.14),'beige':(hx('C3B795',.70),.42,.18,.32,.11,.14),'dark':(hx('514536',.70),.55,.28,.30,.12,.10),
   'olive4':((76,79,55),.50,.22,.32,.10,.14),'bo':((66,72,49),.50,.24,.30,.10,.12),'faded4':((90,92,68),.42,.20,.38,.12,.28),'dark4':((54,60,42),.55,.28,.32,.11,.10),
   'kub':((40,42,44),.30,.30,.30,.09,.10)}
for _k,_h in {'charcoal':'343A3F','wgrey':'565A5D','cool':'505A62','medium':'60676A','faded':'7D8280','dg':'A99A6E'}.items(): V[_k]=(hx(_h,.70),)+V[_k][1:]   # his own colour codes; .70 = brightness of the game's own paint before its light
V['ochre']=((90,75,48),)+V['ochre'][1:]; V['dark']=((72,60,42),)+V['dark'][1:]
CLOTH={'okw':(88,86,74),'ost':(104,94,72),'sov':(86,84,60)}; DUST={'okw':(98,95,87),'ost':(116,104,84),'sov':(112,100,76)}; MUD={'okw':(62,54,43),'ost':(66,53,37),'sov':(60,53,38)}
#            chips dust  mud  fade+ cloud rust soot wheel-dirt contrast
COND={'fresh':(.25,.25,.30,.00,.6,.15,.3,.35,.80),'used':(1.,.9,.9,.04,1.,.5,.6,.9,1.),'dusty':(.8,2.3,1.7,.04,1.1,.4,.6,2.6,.95),'faded':(1.,1.,.8,.28,2.0,.5,.6,1.1,.92),'worn':(2.3,1.3,1.5,.08,1.6,1.7,1.4,1.5,1.12)}
def raster(tr,W,H,sg=1):
    o=np.full((H,W),np.nan,np.float32)
    if tr:
        U=np.concatenate([t[0].reshape(-1,6) for t in tr]).astype(np.float32); A=np.concatenate([t[1].reshape(-1,3) for t in tr]).astype(np.float32); f=lambda a:np.ascontiguousarray(a).ctypes.data_as(ctypes.c_void_p); _u.uvr(len(U),f(U),f(A),W,H,o.ctypes.data_as(ctypes.c_void_p),ctypes.c_float(sg))
    return o
WHEELED='kubelwagen|puma|222|250|halftrack|panzerwerfer|opel|sws|pak36|rak43|m120|zis|45mm|ob25|m30|m1938|bs3'
def zones(O,name,W,H):
    """from the shape: tyre, cloth, wood, brass/ammunition, height over the ground"""
    O=[o for o in O if o[3] is not None and not re.search('(?i)wreck|wrk|crush|crs_|orphan|critical|dmg',o[0])]; one=lambda P:np.ones(P.shape[:2]); ty=[]; Z={}; ys=np.concatenate([o[2][...,1].ravel() for o in O]); lo,hi=np.percentile(ys,1),np.percentile(ys,96)
    grp={}
    for o in O:
        if re.search('(?i)wheel|roller|tire',o[0]+' '+str(o[1])) and not re.search('(?i)steering|sprocket|goblin|suspension',o[0]+' '+str(o[1])): grp.setdefault((o[1],o[0]) if 'at_gun' not in str(o[1]) else o[1],[]).append(o)
    for g in grp.values():
        P=np.concatenate([o[2] for o in g]); a,b=P.reshape(-1,3).min(0),P.reshape(-1,3).max(0); c=(a+b)/2; R=max(b[1]-a[1],b[2]-a[2])/2
        if abs((b[1]-a[1])-(b[2]-a[2]))>.25*R: continue                    # not one round wheel
        for o in g: ty.append((o[3],np.hypot(o[2][...,1]-c[1],o[2][...,2]-c[2])/R))
    Z['r']=raster(ty,W,H); Z['h']=raster([(o[3],(o[2][...,1]-lo)/(hi-lo)) for o in O],W,H,-1)
    for k,p,no in(('cloth','canop|tarp|canvas|sandbag|seat','support|bits'),('wood','ammobox|crate|handle_wood','zz'),('ammo','ammo|shell|casing','ammobox')): Z[k]=np.nan_to_num(raster([(o[3],one(o[2])) for o in O if re.search('(?i)'+p,o[0]) and not re.search('(?i)'+no,o[0])],W,H))>0
    for k in ('ammo','wood'):   # a place on the sheet that the vehicle itself uses too is not ammunition
        if Z[k].any(): Z[k]&=~(np.nan_to_num(raster([(o[3],one(o[2])) for o in O if not re.search('(?i)ammo|shell|casing|crate',o[0])],W,H))>0)
    Z['tyre']=bool(re.search(WHEELED,name)); return Z
def paint(im,kind,army,seed=1,Z=None,keep=None,cold=False,stat=None,camo=None,pos=None,cond='used',soot=None):
    """im BGR, cold: the sheet is already grey (sWS)"""
    T,crease,chip,dust,cl,fade=V[kind]; cc=COND[cond]; chip*=cc[0]; dust*=cc[1]; fade+=cc[3]; cl*=cc[4]; T=np.float32(T); f=im[...,:3].astype(np.float32)[...,::-1]; H,W=f.shape[:2]; u=W/2048; Z=Z or {}
    Y=f@Yc; s=cv2.GaussianBlur(f,(0,0),1.5*u+.5); Ys=s@Yc+1e-3; c=(s[...,0]-s[...,2])/Ys; rg=(s[...,0]-s[...,1])/Ys; use=np.isfinite(Z['h']) if 'h' in Z else np.ones((H,W),bool); no=np.zeros((H,W),bool)
    for k in('cloth','ammo','wood'): no|=Z.get(k,no)
    m=use&~no&(Ys>np.percentile(Ys[use&~no],50)); h,e=np.histogram(c[m],80,(-.4,1.1)); h=np.convolve(h,np.ones(5),'same'); cp=Z.get('cp',e[h.argmax()]+.009); rp=np.median(rg[m&(abs(c-cp)<.08)])   # warmth of this sheet's paint
    d=max(.13,.45*cp); plate=ss(c,cp-d,cp-.45*d) if not cold else np.ones_like(c); hot=(.55 if army=='okw' else .8)*min(cc[5]+.35,1.2)*ss(c-cp,.16 if not cold else .12,.42); wood=ss(rg-rp,.09,.2)*ss(c-cp,.10,.26); dark=ss(Ys,10,26)
    pm=plate*(1-(.32 if army=='okw' else .5)*hot)*(1-(.55 if army=='okw' else .8)*wood)*dark; m2=(pm>.6)&use&~no; base=np.percentile(Ys[m2],62) if m2.sum()>2000 else 80.
    k8=lambda a:cv2.resize(a,(W//8,H//8),interpolation=cv2.INTER_AREA); q,mm=k8(Y),k8((pm>.5).astype(np.float32)); lo=cv2.GaussianBlur(q*mm,(0,0),26*u)/(cv2.GaussianBlur(mm,(0,0),26*u)+.02); lo=cv2.resize(np.where(lo<18,base,lo),(W,H)); loc=base*np.clip(lo/base,.35,1.6)**.5
    tone=np.clip(Y/loc,0,2); tone=np.where(tone>1,1+(tone-1)*.7,tone); tone=1+(tone-1)*cc[8]; hp=(Y-cv2.GaussianBlur(Y,(0,0),6*u+.3))/base
    n1,n2,n3=noise(H,W,110*u,seed),noise(H,W,30*u,seed+1),noise(H,W,5*u+.4,seed+2); gr=noise(H,W,1.1*u+.45,seed+3); hh=np.nan_to_num(Z['h'],nan=.7) if 'h' in Z else np.full((H,W),.7,np.float32)
    # paint: cloudy, faded on top, dark in the joints
    top=ss(hh,.45,1.); t=tone*(1+cl*(.45*n1+.25*n2)+.030*n3+.022*gr)-crease*np.clip(-hp-.02,0,.5)*1.7; md=np.median(t[m2]) if m2.sum()>2000 else 1.; t=t*(.97/max(md,.3)) if md>.97 else t*(.90/max(md,.45)) if md<.90 else t; g=T@Yc; fd=fade*top*(.6+.4*np.clip(n2,-1,1)); C=T*(1-fd[...,None])+(np.float32([g,g,g])*.45+T*.55)*1.16*fd[...,None]; O=C*np.clip(t,.04,2)[...,None]
    if camo: O=camouflage(O,camo,pos,np.clip(t,.04,2),fd,seed)
    # bare steel at worn edges and a few scratches, thin rust next to it
    ed=ss(hp,.09,.30)*chip*(.6+.5*np.clip(n3,-1,1)); st=np.float32([104,103,100]); O=O*(1-ed[...,None])+st*np.clip(tone,.4,1.3)[...,None]*ed[...,None]
    sp=ss(noise(H,W,2.2*u+.5,seed+4)+.6*n2,2.5,3.1)*chip*1.5*(tone>.4); O=O*(1-sp[...,None])+np.float32([62,48,38])*sp[...,None]
    # steel and rubber that the sheet shows as such: neutral, a touch darker than paint
    N=s@Yc; me=f*.35+Y[...,None]*np.float32([1.,.985,.955])*.65; O=O*pm[...,None]+np.where((c>cp)[...,None],(f*.45+Y[...,None]*np.float32([1.10,.98,.84])*.55)*(.86 if army!='okw' else .76),me)*(1-pm[...,None])
    ru=ss(noise(H,W,9*u+.5,seed+6)+.7*n2+2.2*np.clip(hp,-.3,.3),1.6,2.6)*(.26 if army=='okw' else .5)*min(cc[5],1.6)*pm; O=O*(1-ru[...,None])+(np.float32([70,49,37]) if army=='okw' else np.float32([84,55,37]))*np.clip(tone,.3,1.2)[...,None]*ru[...,None]   # small rust spots
    if soot is not None: sk=np.clip(np.nan_to_num(soot)*.75*cc[6]*(.8+.3*np.clip(n2,-1,1)),0,.85); O=O*(1-sk[...,None])+np.float32([26,25,24])*np.clip(tone,.4,1.2)[...,None]*sk[...,None]
    zone=lambda a:cv2.GaussianBlur(a.astype(np.float32),(0,0),.9)[...,None]
    if Z.get('cloth',no).any():
        z=Z['cloth']; b=np.percentile(Y[z],60); wv=1+.05*gr+.05*n3+.07*n2+.05*n1; k=np.float32(CLOTH[army])*(np.clip(Y/b,.1,1.6)**1.15*wv)[...,None]; a=zone(z); O=O*(1-a)+k*a
    if Z.get('wood',no).any(): z=Z['wood']; b=np.percentile(Y[z],60); k=np.float32([98,78,54])*(np.clip(Y/b,.1,1.6)*(1+.06*n3))[...,None]; a=zone(z); O=O*(1-a)+k*a
    # dust from the ground up, mud lowest, dirt in the joints
    low=1-ss(hh,.05,.62); du=np.clip(dust*(.75*low*ss(n2+.5*n3,-1.2,1.4)+.35*ss(1-tone,.12,.6)*(.6+.4*np.clip(n1,-1,1))+(.07 if army=='okw' else .13)*top*ss(n1+n2,.2,2.2)),0,.62); O=O*(1-du[...,None])+np.maximum(np.float32(DUST[army])*(.62 if army=='okw' else .82),T*.93)*np.clip(tone,.25,1.15)[...,None]*du[...,None]
    mu=(1-ss(hh,.02,.34))*ss(n2+.8*n3,-.2,1.5)*min(.42*cc[2],.6)*(1. if army=='okw' else .7); O=O*(1-mu[...,None])+np.float32(MUD[army])*np.clip(tone,.3,1.2)[...,None]*mu[...,None]
    r=Z.get('r'); rub=np.zeros((H,W),np.float32)
    if r is not None:
        r=np.nan_to_num(r,nan=0); rub=ss(r,.70,.74) if Z['tyre'] else ss(r,.84,.87); rub=rub*(1-.85*ss(c,cp-.6*d,cp-.2*d)*ss(Ys,base*.7,base*.95)) if not Z['tyre'] else rub*np.where(r<.80,1-.9*ss(c,cp-.6*d,cp-.2*d),1)   # a painted rim stays painted
        b=np.percentile(Y[rub>.5],55) if (rub>.5).sum()>200 else 60; k=np.float32([44,43,41])*(np.clip(Y/b,.25,1.7)**.9*(1+.04*gr))[...,None]; dd=(min(.22*cc[7],.6)*ss(n2+.6*n3,-.4,1.6))[...,None]; k=k*(1-dd)+np.float32(DUST[army])*.62*dd; a=cv2.GaussianBlur(rub,(0,0),.8)[...,None]; O=O*(1-a)+k*a
    if Z.get('ammo',no).any(): a=zone(Z['ammo']); O=O*(1-a)+f*a
    if keep is not None: a=zone(keep); O=O*(1-a)+f*a
    if stat is not None: stat.update(wood=wood.astype(np.float32),pm=pm,rub=rub,tone=tone,no=no,use=use,d_rgb=f)
    if stat is not None: stat.update(paint_warmth=round(float(cp),2),plate=round(float((pm>.5)[use].mean()),2),rubber=round(float((rub>.5)[use].mean()),2),cloth=round(float(Z.get('cloth',no)[use].mean()),2))
    return np.clip(O,0,255).astype(np.uint8)[...,::-1]
# ---- triangles with their own sheet, position on the vehicle, camouflage ----
def place(O,W,H):
    """where on the vehicle (left and right side the same) each pixel of the sheet lies"""
    return [raster([(o[3],np.abs(o[2][...,i]) if i==0 else o[2][...,i]) for o in O if o[3] is not None],W,H) for i in range(3)]

CAMO={'olive':hx('4F5940',.74),'brown':hx('654638',.74)}   # Olivgruen, Rotbraun
def camouflage(O,names,pos,t,fd,seed):
    """sprayed soft-edged bands over the yellow, laid in space so they run on from plate to plate"""
    X=np.stack([np.nan_to_num(p,nan=0) for p in pos],-1); r=np.random.RandomState(seed*7+1)
    for j,n in enumerate(names):
        q=np.zeros(X.shape[:2],np.float32)
        for k in range(7):
            d=r.normal(0,1,3); d/=np.linalg.norm(d); q+=np.sin((X@np.float32(d))*r.uniform(2.2,5.2)+r.uniform(0,6.28)).astype(np.float32)
        q=q/1.87+.10*noise(*q.shape,18*q.shape[1]/2048,seed+40+j); a=ss(q,.62,.86)*.94; C=np.float32(CAMO[n]); g=C@Yc; C=C*(1-.6*fd[...,None])+(C*.6+g*.4)*1.12*.6*fd[...,None]; O=O*(1-a[...,None])+C*t[...,None]*a[...,None]
    return O

def tread(im,cond='used',army='okw',seed=1):
    """tracks: worn dark steel, dry earth between the links, a little rust"""
    cc=COND[cond]; f=im[...,:3].astype(np.float32)[...,::-1]; H,W=f.shape[:2]; Y=(f@Yc); u=W/2048; b=np.percentile(Y,60)+1; t=np.clip(Y/b,.15,1.9)
    O=np.float32([62,60,58])*t[...,None]; n=noise(H,W,40*u+1,seed); d=np.clip(.20*cc[7]*(1.25-t)+.10*cc[7]*np.clip(n,-1,1),0,.7)[...,None]; O=O*(1-d)+np.float32(DUST[army])*.72*(.5+.5*t[...,None])*d
    r=(ss(n+.6*noise(H,W,6*u+.5,seed+1),.6,1.8)*.35*min(cc[5],1.7))[...,None]; return np.clip(O*(1-r)+np.float32([88,60,42])*t[...,None]*r,0,255).astype(np.uint8)[...,::-1]
