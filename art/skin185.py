"""1.8.5: the paint he chose on 28 Dec, for every sheet of a vehicle or gun. Colours, conditions and who gets what"""
import sys,os,re,cv2,numpy as np; sys.path[:0]=['/work/asset','/work']
import paint185 as P,paint186 as Q
for k_,h_ in{'wgrey':'4D5154','medium':'5E6769','cool':'4E5A6C','faded':'838986','cool15':'7B8A9A','coold':'465161'}.items(): P.V[k_]=(P.hx(h_,.70),)+P.V[k_ if k_ in P.V else 'cool'][1:]   # 1.8.6 (was 565A5D, 60676A, 505A62, 7D8280)
P.V['steel']=((23.,23.5,25.),)+tuple(P.V['kub'][1:])   # 1.8.8 OKW guns: all black metal like the MP 40
#  model: OKW, Ostheer, Ostheer camouflage, condition OKW, Ostheer.   OKW tanks: 5 medium, 4 light, 2 cool, 2 dark
T={'panzer_iv_sdkfz_ausf_i':('medium','dg',0,'fresh','worn'),'panther_ausf_g':('medium','earth',('olive',),'used','used'),'brummbar':('medium','dusty',0,'fresh','worn'),'sturmtiger':('medium','earth',0,'used','fresh'),'jagdtiger':('medium','ochre',('olive',),'worn','fresh'),
 'hetzer':('faded','dg',('olive','brown'),'fresh','fresh'),'elefant':('faded','dg',0,'used','used'),'stug_iii':('faded','earth',0,'used','worn'),'ostwind_flak_panzer':('faded','dg',0,'worn','used'),
 'panzer_ii_luchs_sdkfz_123':('cool','dusty',0,'worn','fresh'),'jagdpanzer_iv_sdkfz_162':('cool','earth',('brown',),'worn','fresh'),'tiger':('wgrey','dg',0,'used','fresh'),'king_tiger_sdkfz_182':('wgrey','dg',('olive','brown'),'used','used'),
 'sdkfz_222':('cool','dusty',0,'used','worn'),'puma_sdkfz_234':('cool','dg',0,'worn','used'),'sdkfz_250':('faded','dg',0,'used','used'),'halftrack':('medium','dg',0,'fresh','worn'),'halftrack_sdkfz_251':('medium','dg',0,'used','used'),'halftrack_sdkfz_251_flak':('faded','dg',0,'worn','used'),'halftrack_sdkfz_251_infrared':('cool','dusty',0,'fresh','used'),
 'panzerwerfer':('wgrey','earth',0,'fresh','worn'),'opel_blitz':('kub','beige',0,'fresh','worn'),'sws_halftrack':('kub','beige',0,'worn','fresh'),'goliath':('medium','dg',0,'used','used'),'kubelwagen':('kub','kub',0,'used','used'),
 'pak40':('wgrey','dg',0,'fresh','worn'),'pak43':('wgrey','dg',0,'used','used'),'lefh18':('wgrey','dusty',0,'fresh','used'),'grw34':('wgrey','earth',0,'used','used'),'pak36':('wgrey','dg',0,'worn','fresh'),'m120':('wgrey','dusty',0,'used','used'),'grw36':('wgrey','dg',0,'used','used'),'leig18':('wgrey','dusty',0,'used','fresh'),'rak43':('wgrey','earth',0,'used','used'),'flak38':('wgrey','dg',0,'used','used'),
 'pak38':('wgrey','dg',0,'used','used'),'sfh18':('wgrey','earth',0,'used','used'),'88':('wgrey','dg',0,'used','used'),'mg08':('wgrey','earth',0,'used','used')}
# 1.8.37: OKW guns medium gray (were Kubelwagen gray)
# 1.8.9: his set of 28 Dec 09:24; levels of wear 1 fresh, 2 used, 3 worn, 4 w4, 5 w5
_C={'medium':'panzer_iv_sdkfz_ausf_i jagdtiger halftrack halftrack_sdkfz_251 halftrack_sdkfz_251_flak halftrack_sdkfz_251_infrared sdkfz_250 panzerwerfer pak40 pak43 lefh18 grw34 pak36 m120 grw36 leig18 rak43 flak38 pak38 sfh18 88','faded':'panther_ausf_g stug_iii hetzer brummbar ostwind_flak_panzer sturmtiger elefant king_tiger_sdkfz_182','cool15':'puma_sdkfz_234 sdkfz_222 panzer_ii_luchs_sdkfz_123','coold':'jagdpanzer_iv_sdkfz_162','wgrey':'tiger mg08','kub':'opel_blitz sws_halftrack kubelwagen goliath'}
_G='pak40 pak43 lefh18 grw34 pak36 m120 grw36 leig18 rak43 flak38 pak38 sfh18 88 mg08 kubelwagen'.split(); _4='tiger elefant stug_iii'.split(); _V=[n for n in T if n not in _G]
_W={'w5':' '.join(_V)+' kubelwagen','w4':' '.join(n for n in _G if n!='kubelwagen')}   # 1.8.38: every vehicle 5, every gun 4 (before: vehicles 3, three heavy ones 4, guns 2)
_O={**{n:'w5' for n in _V},**{n:'w4' for n in _G}}; _O['kubelwagen']='w5'   # both armies the same
for _k,_v in _C.items():
    for _n in _v.split(): T[_n]=(_k,)+T[_n][1:]
for _k,_v in _W.items():
    for _n in _v.split(): T[_n]=T[_n][:3]+(_k,)+T[_n][4:]
for _n,_k in _O.items(): T[_n]=T[_n][:4]+(_k,)
assert set(T)==set(' '.join(_C.values()).split())
SOV={'sov45':('olive4','fresh'),'zis3':('bo','used'),'ml20':('faded4','used'),'b4':('dark4','worn'),'m120':('dark4','used'),'zis2':('bo','fresh'),'m30':('olive4','worn')}
OSTBLACK=False
SEED={'king_tiger_sdkfz_182':52,'panther_ausf_g':10,'hetzer':15,'jagdpanzer_iv_sdkfz_162':16,'jagdtiger':17}
NI={}
for r in('/work/iron/mdl','/tmp/nrm'):
    for d,_,X in os.walk(r):
        if 'skins' not in d:
            for x in X:
                if x.lower().endswith('_nrm.rgt'): NI[x[:-8].lower()]=os.path.join(d,x)
NO='(?i)tread|track|mg_|mg\\d|mg42|_mg|pintle|cable|tool|shove|extinguish|gas_can|jerry|canast|antenna|whee|roller|sprocket|tire|tarp|canvas|canopy|interio|shell|ammo|seat|steering|exh|cargo_|crate|axe|mirro|light|clip|goblin|chunks|suspension|axle|breaks|_bits|mechanism|shelves|granat|branch|sandbag|_case|_round|breech|wood'
SK='(?i)wreck|wrk|crush|crs_|orphan|critical|dmg|damage|destroy|shadow|_dam|sync|_used'
EX={'tiger':((-.6,-.45,.45,.6),(1.5,1.75,2.,2.2),(-3.9,-3.7)),'panzer_iv_sdkfz_ausf_i':((-.35,0,.35),(.9,1.1,1.25),(-3.77,-3.5))}
def sootmap(ex,S,W,H):
    if ex is None: return None
    from scipy.spatial import cKDTree
    t=cKDTree(ex[::3]); return P.raster([(o[3],np.exp(-(t.query(o[2].reshape(-1,3))[0].reshape(o[2].shape[:2])/.28)**2)) for o in S],W,H)
def pieces(p):
    from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components as CC
    k=np.round(p.reshape(-1,3)*200).astype(np.int64); _,g=np.unique(k,axis=0,return_inverse=True); g=g.ravel().reshape(-1,3); n=g.max()+1; a=np.r_[g[:,0],g[:,1]]; b=np.r_[g[:,1],g[:,2]]; _,l=CC(coo_matrix((np.ones(len(a)),(a,b)),(n,n)),False); return l[g[:,0]]
def accents(S,W,H,gun):
    D,M=[],[]; ran=lambda i:((i*7919)%97)/97
    for o in S:
        n=o[0]; p,u=o[2],o[3]; f=np.zeros(len(p)); d=np.zeros(len(p))
        if re.search('(?i)whee|roller|sprocket|tarp|canvas|canopy|ammo|shell|seat|crate|cargo|sandb|branch',n): continue
        if re.search('(?i)mg_|mg\\d|_mg|mg42|secondarygun|treads',n): f[:]=.85
        elif re.search('(?i)exh|muff',n): f[:]=.6
        elif re.search('(?i)goblin|bracket|clamp|hook|hinge|antenna|clip|mount|arm|strut|suspension|axle|light|extinguish|mechanism|slide|telescope|pintle|smoke|breech',n) and not re.search('(?i)armou',n): f[:]=.5
        elif re.search('(?i)door|hatch|cupola|vent|box|canis|gas_can|jerry|deck|engine',n): d[:]=.15
        if not re.search('(?i)barre|mg',n) and len(p)>8:
            l=pieces(p); ext=np.zeros(l.max()+1)
            for i in np.unique(l):
                k=l==i
                if k.sum()<4: continue
                z=np.linalg.norm(np.ptp(p[k].reshape(-1,3),0))
                if z<.07: continue
                if z<(.45 if gun else .80): f[k]=np.maximum(f[k],(.15,.35,.65)[int(ran(int(i))*3)]*(.6 if gun else 1))
                elif z<1.7 and not gun: d[k]=np.maximum(d[k],(.05,.12,.20)[int(ran(int(i))*3)])
        if re.search('(?i)barre',n) and 'mg' not in n.lower(): z=np.abs(p[...,2]); M.append((u,np.clip((z-(z.max()-.30))/.22,0,1)*.7))
        if d.any(): D.append((u,np.repeat(d[:,None],3,1)))
        if f.any(): M.append((u,np.repeat(f[:,None],3,1)))
    return tuple(np.nan_to_num(P.raster(x,W,H)).astype(np.float32) if x else np.zeros((H,W),np.float32) for x in(D,M))
GB='(?i)barrel|breech|piston|mortar_bone|mortar_legs|mortar_leftleg|mortar_rightleg|ch_body|mortar_pivot|rig_mount|rig_.leg|turret_vert|maingun|drill_block|drill_w|flak_gun_root'
def black(S,W,H,m,ar):
    """guns: barrel, breech, gears and other bare metal like an MP 40; shield, legs and frame keep the paint. Ostheer only breech, muzzle and small gear"""
    M=[]
    for o in S:
        n,b=o[0],str(o[1]); p,u=o[2],o[3]; f=np.zeros(len(p))
        if re.search('(?i)whee|sprocket|roller|ammo|shell|bullet|case|stack|ground|tray|live|branch|clip_|carried0[4-7]|board|wood',n): continue
        plate=bool(re.search('(?i)shield|armou',n)) or bool(re.search('(?i)leg_|chassis|platform_pivot|mortar_base|_base_bone',b))
        l=pieces(p) if len(p)>8 else np.zeros(len(p),int); z=np.array([np.linalg.norm(np.ptp(p[l==i].reshape(-1,3),0)) for i in range(l.max()+1)])[l]
        if ar=='okw':
            if re.search(GB,b) and not re.search('(?i)shield|baseplate',n): f[:]=1
            elif m=='flak38': f[z<1.05]=1; f[(z>=1.05)&(p[...,1].mean(1)<.45)]=1
            else: f[z<.40]=.8 if plate else 1
        else:
            if re.search('(?i)breech|drill_block|piston',b+n): f[:]=1
            elif re.search('(?i)barrel|turret_vert',b): f[z<.60]=1
            elif not plate: f[z<.30]=.8
        t=np.repeat(f[:,None],3,1)
        if ar!='okw' and re.search('(?i)barre|cannon',n) and re.search('(?i)barrel$|barrel_reload',b): q=np.abs(p[...,2]); t=np.maximum(t,np.clip((q-(q.max()-.34))/.05,0,1))
        if t.any(): M.append((u,t))
    return np.nan_to_num(P.raster(M,W,H)).astype(np.float32) if M else None
def metal(a,k):
    k=np.clip(cv2.GaussianBlur(k,(0,0),.7),0,1)[...,None]; y=a[...,:3].astype(np.float32)@np.float32([.11,.59,.30]); md=np.median(y[k[...,0]>.6]) if (k>.6).any() else 40; t=np.clip(y/max(md,8),.2,3.4); t=np.where(t>1,1+(t-1)*1.15,t); n=np.float32([19.5,18.5,18])*t[...,None]; return (a*(1-k*.94)+n*k*.94).clip(0,255).astype(np.uint8)
def parts(O,m):
    O=[list(o) for o in O if o[3] is not None and not re.search(SK,o[0]+' '+o[4]+' '+str(o[1]))]; hy=min(o[2][...,1].min() for o in O)
    for o in O:
        if re.search('(?i)geo_tread',o[0]) and np.ptp(o[3][...,0])>.9 and 'tread' not in o[4]: o[4]='*tread'
        if re.search('(?i)tread|track|wheel|leg|foot',o[0]): continue
        p=o[2]; a=np.linalg.norm(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]),axis=1)/2; bad=(p[...,1].max(1)<hy+.10)&(a>.05)&(p.shape[0]>0)
        if bad.any() and m in T and 'pak' not in m: o[2],o[3]=p[~bad],o[3][~bad]
    return [o for o in O if len(o[2])]
def relief_of(im):
    """no relief picture: a soft one out of the paint sheet itself"""
    y=cv2.GaussianBlur(im[...,:3].astype(np.float32)@np.float32([.11,.59,.30]),(0,0),1.2); return -cv2.Sobel(y,-1,1,0)/160,-cv2.Sobel(y,-1,0,1)/160
def skin(O,m,s,im,kind,ar,cond,camo=0,keep=None,gun=False):
    """O: parts(...) of the model, s: name of the sheet (small letters, with _dif)"""
    H,W=im.shape[:2]; sd=SEED.get(m,3+sum(map(ord,m))%40)
    if 'tread' in s: return Q.tread(im,cond,ar,sd)
    g=NI.get(s[:-4]); nm=Q.normals(g) if g else relief_of(im)
    if nm[0].shape!=(H,W): nm=tuple(cv2.resize(x,(W,H),interpolation=cv2.INTER_AREA) for x in nm)
    S=[o for o in O if o[4]==s]
    if not S: print('   sheet without parts',m,s,flush=True); return None
    ex=[o[2].reshape(-1,3) for o in O if re.search('(?i)exh|muff',o[0]+str(o[1]))]; ex=np.concatenate(ex) if ex else None
    if m in EX: a,b,c=EX[m]; ex=np.array([[x,y,z] for x in a for y in b for z in c for _ in range(3)])
    if gun: ex=None
    Z=P.zones(S,{'sov45':'45mm','pak38':'pak36','zis2':'zis','zis3':'zis'}.get(m,m),W,H); cov=lambda f,v=1.:np.nan_to_num(P.raster([(o[3],np.full(o[2].shape[:2],v)) for o in S if f(o[0])],W,H)).astype(np.float32)
    no=(cov(lambda n:re.search('(?i)cable|mg_|mg42|mg34|treads',n))>0).astype(np.float32); fo=np.maximum(cov(lambda n:not re.search(NO,n),.75),cov(lambda n:re.search('(?i)armou|shield_p|panels',n)))
    if ar=='sov' or m in('m120','grw36','grw34','mg08'): fo=None      # mixed sheets: only what the sheet itself shows as paint
    ty=[]
    for gr in {o[0] for o in S if re.search('(?i)wheel|roller',o[0]) and not re.search('(?i)steering|goblin|suspension',o[0])}:
        p=np.concatenate([o[2].reshape(-1,3) for o in S if o[0]==gr]); cc=(p.min(0)+p.max(0))/2; R_=(p[:,1].max()-p[:,1].min())/2
        if abs(np.ptp(p[:,2])/2-R_)<.25*R_: ty+=[(o[3],np.hypot(o[2][...,1]-cc[1],o[2][...,2]-cc[2])/R_) for o in S if o[0]==gr]
    Z['rmin']=np.nan_to_num(P.raster(ty,W,H,-1),nan=9) if ty else np.full((H,W),9.,np.float32)
    gear=(Z['rmin']<3)|(cov(lambda n:re.search('(?i)whee|roller|sprocket|suspension|strut|axle|treaddisc|idler|breaks',n) and not re.search('(?i)steering|spare',n))>0)
    Q.OLDGEAR=ar=='sov' or m=='kubelwagen'      # the jeep and the Soviet guns stay as they are
    a=Q.paint(im,nm,kind,ar,sd,Z,cond,fo,sootmap(ex,S,W,H),no,P.place(S,W,H),camo or None,gear,accents(S,W,H,gun))[0]
    if gun and ((ar=='okw' and kind=='steel') or (ar=='ost' and OSTBLACK)):
        k=black(S,W,H,m,ar)
        if k is not None: a=metal(a,k)
        if ar=='okw' and kind=='steel':   # worn bright edges like on the MP 40
            x_,y_,rv=Q.relief(*nm,W/2048); e=np.clip(rv,0,None); e=np.clip(e/(np.percentile(e,96)+1e-4),0,1.25); w=np.clip(a[...,:3].max(2).astype(np.float32),0,255); dk=np.clip((78-w)/26,0,1)*(1-cv2.GaussianBlur(gear.astype(np.float32),(0,0),1)); e=np.clip((e-.38)/.62,0,1)**1.3*(.25+.75*np.clip(P.noise(H,W,14*W/2048,sd+3)*.6+.45,0,1)); a=np.clip(a.astype(np.float32)+(e*dk*30)[...,None]*np.float32([1.03,1.,.97])+(dk*2.5)[...,None],0,255).astype(np.uint8)
    if keep is not None and keep.any(): k=cv2.GaussianBlur(keep.astype(np.float32),(0,0),.8)[...,None]; a=(a*(1-k)+im[...,:3]*k).astype(np.uint8)
    return a
