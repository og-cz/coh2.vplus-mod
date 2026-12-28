"""1.8.5 second style: applied paint. The paint film is laid new; the shape (joints, edges, bolts) comes from the game's own normal map, not from the dirt drawn into the sheet.
Chips, scratches, dust, soot and rust are separate layers, each with its own strength per condition."""
import sys,re,cv2,numpy as np; sys.path[:0]=['/home/claude','/home/claude/asset']
import paint185 as P,rgt; ss,noise,Yc=P.ss,P.noise,P.Yc
#          groove  sheet  cloud chips scratch dust  mud  fade  soot  rust  shine
C={'fresh':(.42,   .0,   .012, .0,    .06,  .08,  .04, .00,  .22,  .0,   .10),
   'used': (.46,   .0,   .018, .22,   .28,  .42,  .30, .05,  .45,  .05,  .08),
   'worn': (.50,   .0,   .030, 1.45,   .85,  .75,  .65, .16,  .85,  .25,  .07),
   'gear': (.60,   .0,   .040, .80,   .45,  .66,  .70, .03,  .50,  .30,  .05)}
# levels 4 and 5 (28 Dec): level 3 ('worn') with soft layers of its own on top; 1 to 3 are untouched, running gear and tracks are the same on all five
C['w4']=(.50,.0,.031,1.50,.88,.78,.66,.16,.88,.25,.065); C['w5']=(.52,.0,.036,1.80,1.10,1.00,.86,.24,1.0,.45,.05)   # calmer: level 3 with a few extra marks
#      specks grime  rubbed chips steel  runs  stains
WX={'w4':(.10,.17,.12,.12,.10,.20,.0),'w5':(.42,.40,.30,.52,.34,.50,.34)}   # 1.8.38: level 5 is the strongest look (was hardly more than 4)
def vol(X,sc,seed):
    """noise laid in space: a patch runs on from plate to plate"""
    from scipy.ndimage import map_coordinates
    R=np.random.RandomState(seed); o=0
    for f,w in((1,1.),(2.1,.60),(4.3,.38),(8.7,.24),(17.,.15)):
        v=R.normal(0,1,(64,64,64)).astype(np.float32); o=o+w*map_coordinates(v,[(x*f/sc+7*f)%63 for x in X],order=1,mode='wrap')
    return o/(o.std()+1e-6)
#      sheet detail on edges/bolts/seams, its black bare patches, its colour play, how much of its blotches on open plate
DET={'fresh':(.95,.0,.0,.10),'used':(1.,.06,.02,.18),'worn':(1.05,.30,.08,.35),'gear':(1.0,.35,.05,.45)}
OLDGEAR=False; C['gear0']=(.46,.0,.025,.25,.20,.62,.45,.03,.40,.08,.07); DET['gear0']=DET['gear']
DET['w4']=DET['w5']=DET['worn']
def normals(p):
    w,h,b=max(rgt.mips(p)[0],key=lambda x:x[0]); nb=w*h//16; g=rgt.decode(w,h,b)[0][...,1].astype(np.float32); a=np.frombuffer(b,np.uint8).reshape(nb,16)
    a0,a1=a[:,0].astype(np.float32),a[:,1].astype(np.float32); bits=sum(a[:,2+i].astype(np.uint64)<<np.uint64(8*i) for i in range(6)); e=a[:,0]>a[:,1]
    pal=np.stack([a0,a1]+[np.where(e,((7-i)*a0+i*a1)/7,((5-i)*a0+i*a1)/5 if i<5 else (0 if i==5 else 255)) for i in range(1,7)],1)
    px=pal[np.arange(nb)[:,None],np.stack([((bits>>np.uint64(3*t))&np.uint64(7)).astype(int) for t in range(16)],1)].reshape(h//4,w//4,4,4).transpose(0,2,1,3).reshape(h,w)
    return (px-128)/127,(g-128)/127
def relief(nx,ny,u):
    """joints (<0) and raised edges (>0) out of the normal map; flat scratches and pitting are filtered away first"""
    f=lambda a:cv2.bilateralFilter(a.astype(np.float32),9,.18,3.5*u+.5); x,y=f(nx),f(ny); o=0
    for s,w in((1.3,1.),(3.5,.55)): a,b=(cv2.GaussianBlur(q,(0,0),s*u) for q in(x,y)); o=o+w*s*(cv2.Sobel(a,-1,1,0,scale=1/8)+SY*cv2.Sobel(b,-1,0,1,scale=1/8))
    return x,y,o
SY=1
def lines(H,W,n,seed,u):
    r=np.random.RandomState(seed); a=np.zeros((H,W),np.uint8)
    for _ in range(int(n)):
        x,y=r.uniform(0,W),r.uniform(0,H); t=r.normal(.25,.5)+(np.pi/2 if r.rand()<.3 else 0); l=r.gamma(2.,18)*u; k=r.normal(0,.12); q=[(x,y),(x+l*np.cos(t),y+l*np.sin(t)),(x+l*np.cos(t)+l*.7*np.cos(t+k),y+l*np.sin(t)+l*.7*np.sin(t+k))]; cv2.polylines(a,[np.int32(np.array(q)*8)],False,int(r.uniform(90,255)),1,cv2.LINE_AA,3)
    return a.astype(np.float32)/255
def paint(im,nm,kind,army,seed,Z,cond,force=None,soot=None,metal=None,pos=None,camo=None,gear=None,acc=None):
    """armour in its condition; wheels and running gear always in the same used one"""
    a=coat(im,nm,kind,army,seed,Z,cond,force,soot,metal,pos,camo,acc)
    if gear is None or not gear.any(): return a
    b=coat(im,nm,kind,army,seed,Z,'gear0' if OLDGEAR else 'gear',force,soot,metal,pos,camo,acc); g=cv2.GaussianBlur(gear.astype(np.float32),(0,0),.7); return (a[0]*(1-g[...,None])+b[0]*g[...,None]).astype(np.uint8),(a[1]*(1-g)+b[1]*g).astype(np.uint8),nm
def coat(im,nm,kind,army,seed,Z,cond,force=None,soot=None,metal=None,pos=None,camo=None,acc=None):
    """force: places that are painted plate whatever the sheet shows there; metal: places that never are"""
    gr_,sh_,cl,chp,scr,dus,mud,fad,sot,rus,shine=C[cond]; S={}; old=P.paint(im,kind,army,seed,Z,None,False,S,None,None,'used',None)[...,::-1].astype(np.float32)
    H,W=old.shape[:2]; u=W/2048; T=np.float32(P.V[kind][0]); hh=np.nan_to_num(Z['h'],nan=.7); x,y,rv=relief(*nm,u); d=np.clip(-rv,0,None); e=np.clip(rv,0,None); d=np.clip(d/(np.percentile(d,97)+1e-4),0,1.4); e=np.clip(e/(np.percentile(e,97)+1e-4),0,1.3)
    # where the paint lies: holes and jagged stains in the old mask are closed, real tools/rubber/steel stay
    m=S['pm']; k=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(int(17*u)|1,)*2); m=cv2.morphologyEx(m,cv2.MORPH_CLOSE,k); m=ss(m,.30,.55)
    n_,lb,st,_c=cv2.connectedComponentsWithStats((m<.5).astype(np.uint8)); m=np.where((st[:,4]<1500*u*u)[lb],1.,m)
    if force is not None:
        w=cv2.morphologyEx((cv2.GaussianBlur(S['wood'],(0,0),2*u)>.55).astype(np.uint8),cv2.MORPH_OPEN,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(int(9*u)|1,)*2)); force=force*(1-w)
        m=np.maximum(m,(force>0).astype(np.float32))
    if metal is not None: m=m*(1-metal)
    r=Z.get('r'); lim=.66 if Z['tyre'] else .80
    if r is not None: r=np.nan_to_num(r,nan=9); m=np.where(Z['rmin']<lim,1.,m)
    m=m*(1-S['rub']*(Z['rmin']>lim))*(1-S['no'].astype(np.float32)); m=cv2.GaussianBlur(m.astype(np.float32),(0,0),.8*u+.2)
    # soft shading that the sheet carries (under turret, in corners), without its stains
    t=np.clip(S['tone'],.2,1.3).astype(np.float32); t=cv2.morphologyEx(t,cv2.MORPH_CLOSE,k); q=cv2.resize(t,(W//4,H//4),interpolation=cv2.INTER_AREA); q=cv2.bilateralFilter(q,11,.25,5); q=cv2.resize(cv2.GaussianBlur(q,(0,0),2.2*u),(W,H)); q=np.clip(q/np.median(q[m>.6]),.35,1.12)
    if force is not None: q=q*(1-force)+np.clip(q,.93,1.05)*force
    n1,n2,n3,n4=noise(H,W,170*u,seed),noise(H,W,42*u,seed+1),noise(H,W,9*u,seed+2),noise(H,W,2.4*u+.3,seed+3); fine=noise(H,W,1.*u+.4,seed+4); n5=noise(H,W,1.5*u+.3,seed+5)
    # the sheet's own surface: plate irregularities, seams, bolts, worn edges stay; only its black bare patches are painted over, as far as the condition says
    dt,bk,cp_,ft=DET[cond]; to=S['tone'].astype(np.float32); w=np.maximum(cv2.GaussianBlur(S['pm'],(0,0),.8*u+.3),ss(d,.30,.65)); w=np.where(S['pm']>.85,1,w); lo=lambda a:cv2.resize(cv2.GaussianBlur(cv2.resize(a.astype(np.float32),(W//4,H//4),interpolation=cv2.INTER_AREA),(0,0),5*u),(W,H)); fill=(lo(to*w)+.02*.9)/(lo(w)+.02)*(1+.035*n3+.03*n4+.03*n2); we=np.maximum(w,bk); tf=to*we+fill*(1-we); 
    # what is SHAPE stays (where the relief has an edge, bolt, seam), what is only a stain on open plate goes
    nxx,nyy=(cv2.GaussianBlur(z_.astype(np.float32),(0,0),1.1*u+.2) for z_ in nm); ed_=np.abs(cv2.Laplacian(cv2.GaussianBlur(nxx,(0,0),1.2*u),-1))+np.abs(cv2.Laplacian(cv2.GaussianBlur(nyy,(0,0),1.2*u),-1)); ed_=ed_/(np.percentile(ed_[m>.6],93)+1e-5); sh=np.clip(np.maximum(ss(cv2.GaussianBlur(ed_,(0,0),1.6*u),.22,.7),ss(np.maximum(d,e),.20,.5)),0,1); sh=sh*(1-.75*(force>.99)) if force is not None else sh
    soft=cv2.resize(cv2.GaussianBlur(cv2.medianBlur((np.clip(cv2.resize(np.maximum(tf,.5*fill),(W//4,H//4),interpolation=cv2.INTER_AREA),0,1.99)*128).astype(np.uint8),9).astype(np.float32)/128,(0,0),5*u),(W,H)); soft=1+(soft-1)*.55; tf=soft*(1+(tf/np.maximum(soft,.2)-1)*(ft+(1-ft)*sh))
    # painted like a model: every plate lighter in its middle and darker to its edges, seams washed dark, raised edges caught by the light
    ds=cv2.distanceTransform((sh<.6).astype(np.uint8),cv2.DIST_L2,5)/u; pn=cv2.GaussianBlur(ss(ds,2,70),(0,0),7*u); tf=np.clip(1+(tf-1)*dt,.16,1.5)
    if army=='okw' and kind!='wgrey': gr_*=.70; tf=np.where(tf<.8,.8-(.8-tf)*.70,tf)      # softer lines on the lighter greys, they looked drawn
    s=tf*(1-gr_*np.clip(d,0,1))*(.90+.17*pn)*(1+(.30 if kind=='wgrey' else .20 if army=='okw' else .16)*np.clip(e,0,1)**1.3)*(1+cl*(.6*n1+.4*n2)+.008*fine); s=s*(.98/np.percentile(s[m>.6],66)); s=np.where(s>1,1+(s-1)*.55,s)
    top=ss(hh,.45,1.); fd=np.clip(fad*(.35+.65*top)*(1+.7*n1+.4*n2),0,.55)[...,None]; g=T@Yc; col=T*(1-fd)+(T*.6+g*.4)*(1.16 if army=='okw' else 1.02)*fd; O=col*s[...,None]; ff=S['d_rgb']/(S['d_rgb']@Yc+4)[...,None]; dv=np.clip(ff/np.median(ff[m>.6],0)-1,-.5,.8); O=O*(1+cp_*(.5 if army=='okw' else 1)*dv*np.clip(we,0,1)[...,None]); O=P.camouflage(O,camo,pos,s,fd[...,0],seed) if camo else O; sp=np.full((H,W),shine,np.float32)*(1-.5*fd[...,0])
    lay=lambda O,c,a:O*(1-a[...,None])+np.float32(c)*a[...,None]
    # scratches: mostly only a lighter line in the paint, the deep ones down to steel
    L=lines(H,W,2600*scr,seed+9,u); O=O*(1+(.30 if army=='okw' else .16)*L[...,None]*scr**.5)
    # chips: hard little flakes along raised edges, a rim of lighter worn paint round them, dark primer, steel in the middle
    f=.42*n5+.52*n4+.40*n3+.42*n2+1.75*np.clip(e,0,1)*(.75+.35*n1)+.25*ss(-hh,-.35,0); th=3.75-1.35*chp**.6; a1=ss(f,th-.38,th-.22)*(chp>.1)*.35; th=th-(.22 if army!='okw' and chp>.1 else 0); a2=ss(f,th-.02,th+.10); a3=ss(f,th+.42,th+.62)
    O=O*(1-a1[...,None])+np.minimum(col*1.28,255)*s[...,None]*a1[...,None]; O=lay(O,(46,38,33) if army=='okw' else (56,46,37),a2*.88); O=lay(O,(98,97,95),a3); sp=sp*(1-a2)+a3*.45
    deep=ss(L*(n3>1.1),.35,.8)*scr; O=lay(O,(92,90,87),deep*.8)
    # rust: only close to bare metal and in a few joints
    ba=cv2.GaussianBlur(a3,(0,0),5*u); ru=np.clip(rus*(ba*2.2*ss(n3,-.6,1.2)+.35*ss(d,.6,1.1)*ss(n2,.9,1.9)),0,.55); O=lay(O,(80,56,39) if army!='okw' else (52,41,34),ru*.8)
    if cond in WX and pos is not None:
        ks,kg,kr,kc,kt,kn,kq=WX[cond]; X=[np.nan_to_num(p_,nan=0).astype(np.float32) for p_ in pos]; v1,v2,v3,v4=vol(X,1.1,seed+21),vol(X,.50,seed+22),vol(X,.20,seed+23),vol(X,.8,seed+24)
        gm=[np.hypot(cv2.Sobel(p_,-1,1,0),cv2.Sobel(p_,-1,0,1)) for p_ in X]; up=cv2.GaussianBlur(ss(gm[1]/(gm[0]+gm[1]+gm[2]+1e-5),.22,.42),(0,0),2*u)
        # paint rubbed pale, big and soft
        pa=ss(v2+.5*v1,.2,2.2)*kr; O=O*(1-pa[...,None])+(col*.75+g*.25)*1.20*np.clip(s,.5,1.15)[...,None]*pa[...,None]
        # grime: soft dark clouds, heavier in corners and low on the plates
        gr2=np.clip(ss(v1+.35*v2-.35*hh,-.5,1.9)*kg+.25*kg*np.clip(d,0,1),0,.62); O=O*(1-gr2[...,None]*(1-np.float32([.34,.32,.30])))
        # fine black specks as on old plate, thick where the grime sits
        sp1=ss(n5+.55*n4+.75*v1+.30*v3,2.15-.55*ks,2.75-.55*ks)*.62; O=lay(O,(30,28,27),sp1); sp*=1-sp1*.5
        # chips along edges and corners: dark, small, dull steel only in the middle of the bigger ones
        eb=cv2.GaussianBlur(np.clip(e,0,1),(0,0),1.6*u); eb=eb/(np.percentile(eb[m>.6],97)+1e-5); f2=.95*np.clip(eb,0,1.2)+.30*v3+.34*n3+.32*n4+.24*n5+.15*ss(-hh,-.45,0); t2=2.05-.55*kc
        c1=ss(f2,t2-.05,t2+.06); c2=ss(f2,t2+.42-.2*kt,t2+.56-.2*kt); O=lay(O,(43,38,35),c1*.86); st=np.float32([80,80,80])*(1+.08*n2+.10*n4)[...,None]; O=O*(1-.85*c2[...,None])+st*.85*c2[...,None]; sp=sp*(1-c1)+.30*c2
        # thin dark-brown runs, upright plates only
        R=np.random.RandomState(seed+91); a_=cv2.GaussianBlur(R.normal(0,1,(1,4096)).astype(np.float32),(0,0),1.3); a_/=a_.std(); ix=np.clip((X[2]+X[0]*.7)*110+2048,0,4095).astype(int); z=ss(a_[0][ix]+.5*v2+.2*n2,1.5,2.9)*up*ss(v3+v2,-1.2,1.); O=O*(1-(kn*z)[...,None]*(1-np.float32([57,43,35])/112))
        # level 5: one or two soft old rust stains, dark brown
        if kq: q5=ss(v4+.25*v3,2.25,3.1)*kq; O=O*(1-q5[...,None])+np.float32([74,53,40])*(1+.12*n3+.10*n4)[...,None]*np.clip(s,.5,1.1)[...,None]*q5[...,None]
    # soot at the exhausts, soft
    if soot is not None: k_=np.clip(np.nan_to_num(soot)*sot*(.9+.12*n2),0,.85); O=lay(O,(24,23,22),k_); sp*=1-k_
    if pos is not None and dus>.3:   # rain streaks: run down upright plates only, follow the vehicle and not the sheet
        X=[np.nan_to_num(p,nan=0).astype(np.float32) for p in pos]; gm=[np.hypot(cv2.Sobel(p,-1,1,0),cv2.Sobel(p,-1,0,1)) for p in X]; up=ss(gm[1]/(gm[0]+gm[1]+gm[2]+1e-5),.22,.42); R=np.random.RandomState(seed+77); a=cv2.GaussianBlur(R.normal(0,1,(1,4096)).astype(np.float32),(0,0),2.2); a/=a.std(); b=cv2.GaussianBlur(R.normal(0,1,(1,4096)).astype(np.float32),(0,0),9); b/=b.std(); ix=np.clip((X[2]+X[0]*.7)*90+2048,0,4095).astype(int); z=ss(a[0][ix]+.7*b[0][ix]+.35*n1,.5,2.2)*cv2.GaussianBlur(up,(0,0),2*u)
        O=O*(1-(z*(.24 if dus<1 else .55))[...,None]*(1-np.float32(P.MUD[army])/110))
    # accents: vents and grilles dark, hatches and boxes a shade off the hull, fittings and gun parts dark steel
    gl=cv2.GaussianBlur((ed_>.8).astype(np.float32),(0,0),9*u); vent=ss(gl,.36,.55); O=O*(1-.58*vent[...,None])
    if acc is not None:
        g3=lambda a:cv2.GaussianBlur(a,(0,0),.7*u+.2); O=O*(1-1.7*g3(acc[0])[...,None]); sa=np.clip(g3(acc[1])*(1+.10*n2),0,1)*m; O=O*(1-sa[...,None])+np.float32([37,38,41])*(np.clip(s,.2,1.25)*(1+.9*np.clip(e,0,1)))[...,None]*sa[...,None]; sp=sp+.16*sa
    if cond=='gear' and pos is not None:   # one used look for the running gear of every vehicle: dark grease and grime, dust stays in the corners
        X=[np.nan_to_num(p_,nan=0).astype(np.float32) for p_ in pos]; v1,v3=vol(X,.45,55),vol(X,.12,56); k_=np.clip(.30*ss(v1+.4*v3,-.4,1.7)+.30*np.clip(d,0,1),0,.55); O=O*(1-k_[...,None]*(1-np.float32([.34,.31,.29])))
        # rolled on for weeks: rim rubbed to dull steel, grease round the hub, dust only in patches
        rr=np.nan_to_num(Z['rmin'],nan=9.) if Z.get('rmin') is not None else np.full(e.shape,9.); wh=rr<1.05; hub=ss(-rr,-.34,-.14)*wh*(.45+.25*n3); O=O*(1-np.clip(hub,0,.75)[...,None]*(1-np.float32([.40,.37,.34]))); ed=np.clip(np.clip(e,0,1)**1.2*(.55+.45*v3),0,1)*.55; rim=(ss(rr,.70,.78)*ss(-rr,-.86,-.80) if Z['tyre'] else ss(rr,.88,.95))*wh*np.clip(.55+.5*n3+.3*n4,0,1)*.60; st=np.clip(np.maximum(ed,rim),0,.7); O=lay(O,(92,90,87),st); q_=ss(n5+.5*n4+.6*v3,1.7,2.3)*.55; O=lay(O,(33,30,28),q_)
    if cond not in('gear','gear0'): yo=(old@Yc)[...,None]; k_=.55*(1-(S['no']|(S['wood']>.4)))[...,None]; old=old*(1-k_)+yo*np.float32([1.02,1.,.95])*k_
    old=np.clip(old,0,255); O=O*m[...,None]+old*(1-m[...,None]); sp=sp*m+.10*(1-m)
    # dust from below and in the joints, dry mud lowest; soft-edged, no pattern over the plates
    low=1-ss(hh+.05*n1+.03*n2,.10,.88); DU=np.float32(P.DUST[army])*(.72 if army=='okw' else np.float32([.74,.70,.68])); du=np.clip(dus*(.55*low*(1+.22*n1+.18*n2)+.34*np.clip(d,0,1)*(1+.3*n2)+.16*top*ss(n1,-.2,1.6)),0,.60)*(1-.6*S['rub']); O=O*(1-du[...,None])+DU*np.clip(s,.5,1.05)[...,None]*du[...,None]
    mu=np.clip(mud*(1-ss(hh+.05*n2+.02*n3,.12,.34))*(.62+.15*n3),0,.8); O=O*(1-mu[...,None])+np.float32(P.MUD[army])*(1+.07*n3+.05*n4)[...,None]*mu[...,None]; sp*=(1-du)*(1-mu)
    return np.clip(O,0,255).astype(np.uint8)[...,::-1],np.clip(sp*255,0,255).astype(np.uint8),nm

def tread(im,cond,army,seed=1):
    """tracks: the sheet's own links, dark worn steel, earth between them; the same on every vehicle whatever its armour looks like"""
    f=im[...,:3].astype(np.float32)[...,::-1]; H,W=f.shape[:2]; u=max(W,H)/1024; Y=f@Yc; Y=Y/(cv2.GaussianBlur(Y,(0,0),40*u)+8); t=np.clip(Y/np.percentile(Y,60),.15,2.)
    O=np.float32([33,32,31])*(t**1.2)[...,None]; n=noise(H,W,30*u+1,seed)+.6*noise(H,W,7*u+.6,seed+1); e=ss(t,1.15,1.65)*.40; O=O*(1-e[...,None])+np.float32([84,83,81])*e[...,None]
    d=np.clip(.52*(1.45-t)*(1+.7*n),0,.80)[...,None]; ru=(ss(n,.5,1.8)*.20)[...,None]; O=O*(1-d)+np.float32(P.MUD[army])*d; O=O*(1-ru)+np.float32([58,42,31])*t[...,None]*ru
    return np.clip(O*.9,0,255).astype(np.uint8)[...,::-1]
