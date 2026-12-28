"""V+ asset pack: one folder per (look x base soldier), each with the animation list of the soldier it replaces. python3 mkasset3.py out.sga"""
import sys,os,re,json,zlib,struct,numpy as np,cv2; OUT_=(sys.argv+[''])[1]; sys.path.insert(0,'/work/asset'); import mkasset as m,tex,meshes as M,roster as Ro; from rgmio import Rgm
ck=m.ck; T={int(k):v for k,v in json.load(open('/tmp/designs.json')).items()}; R='/work/asset/'; GUID=m.GUID; ROOT='art/armies/%s/soldiers/'%GUID; W=lambda p:p.replace('/','\\')
ANI=json.load(open('/tmp/animators.json'))   # soldier -> animator of the game
PACKS=('/tmp/y_t/data','/tmp/x_base/data','/tmp/bs'); OWN={'officer':R+'src/off/ArtGermanEF/officer','hmg':R+'src/m2/hmg/ArtGermanEF/hmg'}
NRM={'c':'src/m2/officer/skins/winter/ArtGermanEF/officer_nrm.rgt','h':'src/m2/hmg/ArtGermanEF/hmg_nrm.rgt'}
import collars as CO_,gear2 as G_,variants as V_,trees169 as TR
SSN={140,167,143,144,126,16,18,20,31,32,94,95,97,104,105,106,107}   # looks cut like the SS jacket: its own relief
TPL={'o':R+'src/off/ArtGermanEF/officer_dif.rgt','c':R+'src/m2/officer/skins/winter/ArtGermanEF/officer_dif.rgt','h':R+'src/m2/hmg/ArtGermanEF/hmg_dif.rgt'}
REF={'o':'art\\armies\\german\\soldiers\\officer\\officer','c':'art\\armies\\german\\soldiers\\officer\\skins\\winter\\officer','h':'art\\armies\\german\\soldiers\\hmg\\hmg'}
def flat(src,boxes):
    """normal map with flat areas (pixels x0,y0,x1,y1)"""
    b=open(R+src,'rb').read(); L=ck.parse(b); dx=next(c for c in next(c for c in L if c[1]==b'TSET')[5] if c[1]==b'TXTR')[5][0][5]; g=lambda t:next(c for c in dx if c[1]==t); tm=g(b'TMAN')[5]; n=struct.unpack_from('<I',tm)[0]; S=[struct.unpack_from('<2I',tm,4+8*i) for i in range(n)]; td=g(b'TDAT')[5]; q=0; o=b''; nt=struct.pack('<I',n); F=np.frombuffer(bytes([128,128,0,0,0,0,0,0])+struct.pack('<2H',32<<5,32<<5)+bytes(4),np.uint8)
    for a,z in S:
        r=td[q:q+z]; q+=z; r=zlib.decompress(r) if a!=z else r; lv,w,h,_=struct.unpack_from('<4I',r); bw,bh=max(1,w//4),max(1,h//4); B=np.frombuffer(r[16:],np.uint8).copy().reshape(bh,bw,16); k=1024/w
        for x0,y0,x1,y1 in boxes: B[int(y0/k/4):int(np.ceil(y1/k/4)),int(x0/k/4):int(np.ceil(x1/k/4))]=F
        r=r[:16]+B.tobytes(); c=zlib.compress(r,9); c=c if len(c)<len(r) else r; nt+=struct.pack('<2I',len(r),len(c)); o+=c
    g(b'TMAN')[5]=nt; g(b'TDAT')[5]=o; return b[:36]+ck.ser(L)
def nolod(b):
    """every group is always shown (as in the game's own hmg soldier)"""
    L=ck.parse(b)
    def f(X):
        for e in X:
            if e[1]==b'LSBP': e[5]=e[5][:1]; e[5][0][5]=struct.pack('<I',0)
            elif e[0]==b'FOLD': f(e[5])
    f(L); return b[:36]+ck.ser(L)
def own_names(b):
    """the coat is a second model on the same man: its parts, mesh and material need names of their own, or the game shows only one of the two"""
    for a,c in ((b'lod0_',b'cot0_'),(b'lod1_',b'cot1_'),(b'lod2_',b'cot2_')): b=b.replace(a,c)
    b=re.sub(rb'(?<![\\\\a-z])officer(?![_\\\\a-z])',b'offcoat',b); return b.replace(b'soldiers\\officer\\officer\0',b'soldiers\\officer\\offcoat\0')
files={}; made=set(); HEADS={140:'v_head_h',141:'v_head_r',142:'v_head_g',143:'v_head_k',128:'v_head_m1',129:'v_head_m2'}; FIX={'m1':('01','blond'),'m2':('11','light')}   # men without a cap: one fixed head, so that the hair fits
def uniq(b,t):
    """every extra part of a man needs names of its own (parts, mesh, material): with equal names the game draws only one of them. Same lengths, so nothing moves"""
    for a,c in ((b'body',b'bod'+t),(b'hat',b'ha'+t),(b'accessory_01',b'accessor'+t+b'_01')): b=b.replace(struct.pack('<I',len(a))+a,struct.pack('<I',len(a))+c)
    b=b.replace(b'soldiers\\hmg\\hmg\0',b'soldiers\\hmg\\hm'+t+b'\0'); return re.sub(rb'(?<![\\\w])hmg(?![\\\w])',b'hm'+t,b)
OSTC={1:'gray',2:'green',3:'gray',4:'green'}; OKWC={2:'gray',4:'dark',5:'gray',6:'dark',7:'steel'}
def LEGCOL(n,l):
    if n==140: return 'black'
    if l==8: return 'sa'
    if n in(127,128,129,130,1,2,5): return 'black'
    return 'brown' if n==65 and l!=2 else (OSTC if n in(58,60,63,64,65,66,67,68,111,112,113,114) else OKWC)[l]
def ref(b,k,name,nrm=None):
    open('/tmp/_r.rgm','wb').write(b); b=m.retarget('/tmp/_r.rgm',REF[k]+'_dif',W(ROOT)+'tex\\%s_dif'%name)
    if nrm: open('/tmp/_r.rgm','wb').write(b); b=m.retarget('/tmp/_r.rgm',REF[k]+'_nrm',W(ROOT)+'tex\\%s'%nrm)
    return b
def texture(name,k,img):
    p=ROOT+'tex/%s_dif.rgt'%name
    if p in files: return
    assert img is not None,name
    if img.shape[:2]!=(1024,1024): img=cv2.resize(img,(1024,1024),interpolation=cv2.INTER_LINEAR)
    tex.write(img,TPL[k],'/tmp/_t3.rgt','tool:'+W(p)[:-4]+'.tga'); files[p]=open('/tmp/_t3.rgt','rb').read()
def plainfmt(img,p):
    """picture for reflection values, kept as plain numbers like the game's own _spc and _gls files (kind 13)"""
    tex.write(img,TPL['o'],'/tmp/_t4.rgt','tool:'+W(p)[:-4]+'.tga'); b=open('/tmp/_t4.rgt','rb').read(); L=ck.parse(b); dx=next(c for c in next(c for c in L if c[1]==b'TSET')[5] if c[1]==b'TXTR')[5][0][5]; f=next(c for c in dx if c[1]==b'TFMT'); f[5]=f[5][:16]+struct.pack('<I',13)+f[5][20:]; files[p]=b[:36]+ck.ser(L)
fin=lambda t:cv2.imread(R+'final_%s.png'%t)
dark=lambda im,k=.5:(im.astype(np.float32)*k).clip(0,255).astype(np.uint8)   # helmets: much darker
def opencoat_tex(t):
    im=fin(t); im[455:494,:770]=im[500:539,:770]
    if t in('t100n','t102n'): im[890:1024,686:724]=im[890:1024,726:764]   # leftover of the army coat's colour next to the sleeve
    lt=cv2.resize(im[120:380,120:380],(256,256)).astype(np.float32)*1.75; cv2.rectangle(lt,(0,-20),(255,275),(17,19,18),5); lt=lt.clip(0,255).astype(np.uint8); x0,y0,x1,y1=[int(round(v*1024)) for v in M.PATCH]
    im[max(0,y0-6):y1+6,x0-8:x1+8]=cv2.copyMakeBorder(cv2.resize(lt,(x1-x0,y1-y0)),min(6,y0),6,8,8,cv2.BORDER_REPLICATE); im[300:500,790:990]=(23,24,24); return im
def part(name,b,rgo,k,texname,img,nrm):
    """extra model listed in the soldier's animation list, like a weapon"""
    d=ROOT+name+'/'; 
    t_={'helm':b'q','cap_':b'q','legs':b'x','kit_':b'k','hair':b'z','glas':b'w','patc':b'y'}.get(name[2:6])
    if name not in made: b=ref(b,k,texname,nrm); files[d+name+'.rgm']=uniq(b,t_) if t_ else b; files[d+name+'.rgo']=uniq(rgo,t_) if t_ else rgo; texture(texname,k,img); made.add(name)
    return name
HR=nolod(M.rd(R+'src/m2/hmg/ArtHigh/hmg.rgo')); OR=M.rd(R+'src/off/ArtHigh/officer.rgo'); OPEN=None
files[ROOT+'tex/gear_nrm.rgt']=G_.write_nrm(open(R+NRM['h'],'rb').read(),ck); files[ROOT+'tex/ss_nrm.rgt']=open(R+'ss_black_nrm.rgt','rb').read(); files[ROOT+'tex/flat_nrm.rgt']=flat(NRM['h'],[(0,0,1024,1024)]); files[ROOT+'tex/open_nrm.rgt']=flat(NRM['c'],[(770,0,1024,540)])
def extra(kind):
    if kind in('splinter','oak'): return part('p_helm_'+kind,M.helmet(),HR,'h','helm_'+kind,fin('helm_'+kind),None)
    if kind=='gog': import goggles as GG_; return part('p_helm_gog',GG_.rgm(),HR,'h','helm_gog',GG_.tex_(),'flat_nrm')
    if kind in('m43','m43g','strap','para','band','cover','patch'): import headgear as HG_; q='p_'+('patch' if kind=='patch' else 'cap_'+kind if 'm43' in kind else 'helm_'+kind); return part(q,HG_.rgm(kind),HR,'h',q[2:],HG_.tex_(kind),'flat_nrm')
    if kind in('army','dark'): return part('p_helm_army',M.helmet(),HR,'h','helm_army',dark(fin('helm_army')),None)
    if kind in('gray','green'): return part('p_helm_ss',M.helmet(),HR,'h','helm_ss',dark(fin('helm_ss'),.7),None)
    return part('p_cap_'+kind,M.cap(),HR,'h','cap_'+kind,cv2.imread('/tmp/kepi_%s.png'%kind),'flat_nrm')
def hair_part(q,ex):
    import hair2 as H2,faces as FC_
    if q in FIX: n,c=FIX[q]; st='m'; mo=None
    else: n,c,_=FC_.KIND[q]; st=FC_.STYLE[q]; mo=lambda P:FC_.morph(q,P)
    ex.append(part('p_hair_'+q,H2.rgm(n,st,mo),HR,'h','hair_%s_%s'%(c,st),H2.tex_(c,st),'flat_nrm'))
RIGHT_={'mp40':'p_mp40_q','stg':'p_stg_q','luger':'p_luger_q'}
def right_gun(k):
    import dual as DU_; n=RIGHT_[k]
    if n not in made: made.add(n); a,b=DU_.right(k); files[ROOT+n+'/'+n+'.rgm']=a; files[ROOT+n+'/'+n+'.rgo']=b
    return n
GUNS_={'luger':'p_luger_l','mp40':'p_mp40_l','stg':'p_stg_l','rluger':'p_luger_r'}
def hand_gun(k):
    import dual as DU_; n=GUNS_[k]
    if n not in made: made.add(n); a,b=DU_.gun(k); files[ROOT+n+'/'+n+'.rgm']=a; files[ROOT+n+'/'+n+'.rgo']=b
    return n
def two_guns():
    import dual as DU_; n='v_smg_d'
    if n not in made: made.add(n); a=TR.tree(files,made,ROOT,'sub_machine_guns','a'); DU_.always(files,ROOT,a,n)
    return n
def smg_two(a):
    import dual as DU_; n=a+'q'
    if n not in made: made.add(n); DU_.second(files,ROOT,a)
    return n
IDL='/tmp/an1/'; IDN={0:'g',1:'k',2:'t'}
def idle_tree(w,style):
    """copy of the game's own weapon animations in which the relaxed standing poses are exchanged for its kneeling (1) or alert (2) ones"""
    n='v_%s_%s'%({'rifle':'rifle','sub_machine_guns':'smg','pistol':'pistol'}[w],IDN[style])
    if n in made: return n
    made.add(n); g=lambda x:next((open(IDL+a+'art__armies__common__weapons__%s__%s.%s'%(w,w,x),'rb').read() for a in ('ArtHigh__','ArtArmies__') if os.path.exists(IDL+a+'art__armies__common__weapons__%s__%s.%s'%(w,w,x))),None); b=g('rgo'); L=ck.parse(b); have=set()
    def walk(X,pa,f):
        for e in X:
            q=pa+(e[3].rstrip(b'\0').decode('latin1'),) if e[0]==b'FOLD' else pa
            if e[1]==b'MOTN' and len(e[5])>4: f(e,q)
            if e[0]==b'FOLD': walk(e[5],q,f)
    nm=lambda e:e[5][4:4+struct.unpack_from('<I',e[5])[0]].decode('latin1')
    walk(L,(),lambda e,q:have.add(nm(e))); c=[0]; pre='ready\\stand\\stop\\calm_idles\\'
    HUB={'1':'a','2':'b'}
    GRIP=(2,3,4,6,8)
    def new(o):
        if style==0: k=re.findall(r'\d+$',o); return pre+'hub_a\\%02d'%GRIP[(int(k[0]) if k else 1)%5]
        t=o[len(pre):]; d='ready\\kneel\\stop\\calm_idles\\' if style==1 else 'ready\\crouch\\stop\\tense_idles\\'
        if w=='sub_machine_guns': k=int(t[-2:]); return d+('smg_idle_kneel_calm_%02d'%((k-1)%5+1) if style==1 else 'hub_a\\idle_tense_a_%02d'%k)
        h,x=t.split('\\'); m_=re.match(r'(?:hub)?(\w)_(?:2|to)_(?:hub)?(\w)_?$',x)
        if m_: C_=[d+h+'\\%s_to_%s'%m_.groups(),d+h+'\\hub%s_2_hub%s'%m_.groups()]
        else: k=int(x); P=lambda k:[d+h+'\\%02d'%k,d+h+'\\anim%02d'%k,d+h+'\\idle%02d'%k]; C_=P(k)+[y for j in range(1,9) for y in P((k+j)%8+1)]
        y=next(y for y in C_ if y in have)
        return hold(y) or y
    KN='ready\\kneel\\stop\\calm_idles\\'; KGRIP=('01','03','05','06','08','03')
    def hold(o):
        """the game's kneeling pose b leaves the gun 16 cm away from the hand (measured in the animation): use pose a, both hands on the gun"""
        if w=='rifle' and o.startswith(KN) and ('hub_b\\' in o or '_to_b' in o or o in(KN+'hub_a\\02',KN+'hub_c\\06')): k=re.findall(r'\d+$',o); return KN+'hub_a\\'+KGRIP[int(k[0])%6 if k else 0]
        if w=='pistol' and o==KN+'hub_a\\anim04': return KN+'hub_a\\anim01'
    def f(e,q):
        o=nm(e)
        if o.startswith(pre) and 'female' not in o and 'nopivot' not in o: y=new(o); assert y in have,(o,y); k=4+len(o); e[5]=struct.pack('<I',len(y))+y.encode('latin1')+e[5][k:]; c[0]+=1
        elif hold(o): y=hold(o); assert y in have,(o,y); k=4+len(o); e[5]=struct.pack('<I',len(y))+y.encode('latin1')+e[5][k:]; c[0]+=1
    walk(L,(),f); d=ROOT+n+'/'; files[d+n+'.rgo']=b[:36]+ck.ser(L); assert c[0]>=7,(w,c)
    for x in ('rga','rgm','mua','muax','sua','rpb'):
        v=g(x)
        if v: files[d+n+'.'+x]=v
    print('idle',n,c[0]); return n
def legs_wider(b,w,calf=0.):
    """breeches and boots of the Knight's Cross squad 13 percent thicker, each around the middle of its own leg"""
    import legs2 as L_; r=Rgm(b); P=r.pos(); v=np.where((P[:,1]<1.0)&(P[:,1]>.0)&(np.abs(P[:,0])<.34))[0]; own=np.unique(r.tri('lod0_body')) if any(g[0]=='lod0_body' for g in r.g) else v; uv=r.uv()*1024; v=v[((uv[v,0]<618)&(uv[v,1]<412))|(P[v,1]<.55)]
    ys,C=L_.axis(P[v]); s=np.where(P[v,0]>=0,1,-1); c=np.stack([np.where(s>0,np.interp(P[v,1],ys,C[1][:,j]),np.interp(P[v,1],ys,C[-1][:,j])) for j in(0,1)],1); k=1+(w-1)*np.interp(P[v,1],[.0,.06,.85,.99],[.6,1,1,.0]); k=k+calf*np.interp(P[v,1],[.14,.24,.34,.44,.54],[0,.6,1,.7,0])*(1+.45*np.clip((c[:,1]-P[v,2])/.06,-.6,1)); q=P[v].copy(); q[:,[0,2]]=c+(q[:,[0,2]]-c)*k[:,None]; q[:,0]=np.where(s>0,np.maximum(q[:,0],np.minimum(P[v,0],.004)),np.minimum(q[:,0],np.maximum(P[v,0],-.004))); r.setpos(v,q); return r.out()
def waist(b,w):
    """upper body a little stronger or slimmer; arms, shoulders and neck stay"""
    r=Rgm(b); P=r.pos(); v=np.where((P[:,1]>.86)&(P[:,1]<1.52)&(np.abs(P[:,0])<.235))[0]; q=P[v].copy(); cz=np.median(q[:,2]); k=1+(w-1)*np.interp(q[:,1],[.86,.95,1.30,1.42,1.52],[.35,1,1,.6,0])*np.interp(np.abs(q[:,0]),[.17,.235],[1,0]); q[:,0]*=k; q[:,2]=cz+(q[:,2]-cz)*k; r.setpos(v,q); return r.out()
SA_=(1,5,127,128,129,130,161,167)   # the SA squad: strong calves, no pistol holster
def soldier(look,anim):
    global OPEN
    n_,kit=Ro.num(look),Ro.gear(look)
    name,base=Ro.model(look,anim)
    if name in made: return name
    made.add(name); d=ROOT+name+'/'; sp,tx=T[n_]; ex=[]; k=sp[0]; nrm='ss_nrm' if n_ in SSN else None
    if sp=='open':
        q=tx.split('|'); hat=len(q)<3; k='o'; tx=q[0]; b=M.officer(hat,False) if 0 else M.open_body_bytes(hat); rgo=nolod(OR)
        if OPEN is None: OPEN=M.open_coat()[0]
        ex.append(part('p_coat_'+q[1],own_names(OPEN),own_names(nolod(OR)),'c','open_'+q[1],opencoat_tex(q[1]),'open_nrm'))
        if not hat: ex.append(extra('gray' if q[2]=='h' else q[2]))
    else:
        s,_,kp=sp.partition('!'); s,_,hl=s.partition('+'); hat=not(kp or hl); hat=hat and kit!='n' and n_ not in(140,142); k='c' if s=='c' else 'o'; rgo=OR
        b=M.coat(hat) if s=='c' else M.officer(hat,not(s=='o' and hl) and n_!=140 and n_ not in SA_ and n_ not in (159,160))
        if n_==142: q_=Rgm(b); M.drop(q_,['accessory']); b=q_.out()
        if n_==141: import faces as FC_; b=FC_.fat(b)
        if n_ in(140,143,159): import faces as FC_; b=FC_.stout(b,n_)
        if k=='o':
            wl,wt=Ro.build(look)
            if wl>1 or n_ in SA_: b=legs_wider(b,wl,.17 if n_ in SA_ else 0.)
            if wt!=1 and n_ not in(140,141,142,143,159): b=waist(b,wt)
        lg=Ro.legs(look) or (3 if n_==140 else 0)
        if lg:
            import legs2 as L_; b=L_.width(L_.cutlegs(b),L_.TYPES[lg][5]); lc=LEGCOL(n_,lg); ex.append(part('p_legs_%d_%s'%(lg,lc),L_.rgm(lg),HR,'h','legs_%d_%s'%(lg,lc),L_.tex_(lg,lc),'legs_%d_nrm'%lg if lg!=8 else 'flat_nrm')); q_=ROOT+'tex/legs_%d_nrm.rgt'%lg; files[q_]=open(G_.GR+L_.TYPES[lg][3]+'_nrm.rgt','rb').read()
        if n_ in(140,142): hair_part(HEADS[n_][7:],ex)
        if n_==143: import faces as FC_; ex.append(part('p_glasses',FC_.glasses(),HR,'h','gear',G_.atlas(),'gear_nrm'))
        if n_ in (108,109,110,111,112,119,125,129): import sleeves; b=sleeves.mesh(b)[0]
        if (hl or kp) and kit!='n': ex.append(extra('gog' if hl and str(look) in Ro.GOGGLES else Ro.HELM.get(str(look)) or hl or kp))
        if k=='c': nrm=None
        if k=='o' and kit in ('b','d','f','g') and not lg: b=V_.slim(b)
    if str(look) in Ro.PATCH: ex.append(extra('patch'))
    if str(look) in Ro.DUAL: ex+=[hand_gun(k) for k in GUNS_ if k!='rluger' or str(look) in Ro.ALWAYS]+([] if str(look) in Ro.ALWAYS else [right_gun(k) for k in RIGHT_])
    if kit in tuple('abcdef'): ex.append(part('p_kit_'+kit,G_.rgm(kit),HR,'h','gear',G_.atlas(),'gear_nrm'))
    if kit=='n':
        hair_part(HEADS[n_][7:],ex)
    if kit in ('h','m'): ex.append(part('p_kit_'+kit,G_.rgm(kit,True),HR,'h','gear',G_.atlas(),'gear_nrm'))
    if n_==160:   # leather: real reflection
        for x in('spc','gls'): open('/tmp/_r.rgm','wb').write(b); b=m.retarget('/tmp/_r.rgm',REF[k]+'_'+x,W(ROOT)+'tex\\t160_'+x); plainfmt(cv2.imread(R+'final_t160_%s.png'%x),ROOT+'tex/t160_%s.rgt'%x)
    tx=tx+'np' if kit in('e','f') and os.path.exists(R+'final_%snp.png'%tx) else tx; files[d+name+'.rgm']=ref(b,k,tx,nrm); files[d+name+'.rgo']=rgo; ck_=CO_.kind(tx); texture(tx,k,CO_.clean(fin(tx),ck_,tx))
    # 1.8.0: crisp collars
    if ck_: ex.append(part('p_col_'+ck_,CO_.closed(ck_) if 'p_col_'+ck_ not in made else b'',CO_.names(nolod(OR)),'o','collars_a',CO_.atlas(),'flat_nrm'))
    elif tx in CO_.LAY:
        q_='p_col_'+tx.replace('_','')[:12]; ex.append(part(q_,CO_.opened(tx,b if n_ in(143,159) else M.coat(True) if k=='c' else M.officer(True)) if q_ not in made else b'',CO_.names(nolod(OR)),k,'collars_b',CO_.patches(),'flat_nrm'))
    bn=base.split('/')[-1]; ab=None
    for p in PACKS:
        f='%s/art/armies/%s.abp'%(p,base)
        if ab is None and os.path.exists(f): ab=open(f,encoding='latin1').read()
    if ab is None: ab=open(OWN[bn]+'.abp',encoding='latin1').read()
    ar=base.split('/')[0]; ab=re.sub(r'--[^\n]*','',ab); L=re.findall(r'"([^"]+)"',ab); L=[x.replace('\\\\','\\') for x in L]; assert sum(x.lower()==bn.lower() for x in L)==1,(bn,L); new='newmotiontree' in ab.lower(); out=[]
    # the full animation list written out, like the workshop soldiers have it: own head (hair) and always the richer set of rifle animations
    for x in TREE: out.append('..\\..\\..\\'+(('%s\\soldiers\\%s\\%s'%(GUID,*((HEADS.get(n_,'v_head_b' if n_ in Ro.BLOND else 'v_head_a'),)*2))) if x=='common\\base\\basehead\\basehead' else x))
    P=lambda n:'..\\..\\..\\%s\\soldiers\\%s\\%s'%(GUID,n,n)
    for x in L:
        if 'motiontree' in x.lower(): continue
        if x.lower()==bn.lower(): out+= [P(name)]+[P(e) for e in ex]; continue
        if x.startswith('..\\..\\..\\'): y=x
        elif x.startswith('..\\..\\'): y='..\\..\\..\\%s\\%s'%(ar,x[6:])
        else: raise SystemExit('path '+x)
        if y.lower() not in [z.lower() for z in out]: out.append(y)
    if any('pistol_luger' in z.lower() for z in out) and not any(z.lower().endswith('weapons\\pistol\\pistol') or 'v_pistol' in z for z in out): out.insert(12,'..\\..\\..\\common\\weapons\\pistol\\pistol')
    st_=Ro.IDLE.get(str(look),'a')
    if base.split('/')[-1]!='hmg':
        for i,y in enumerate(out):
            q=y.split('\\')
            if q[-3:-2]!=['weapons'] or q[3]!='common': continue
            v=None
            if q[-1] in('rifle','rifle_new'): v=TR.tree(files,made,ROOT,'rifle',st_)
            elif q[-1]=='sub_machine_guns': v=TR.tree(files,made,ROOT,'sub_machine_guns',{'l':'k'}.get(st_,st_))
            elif q[-1]=='pistol' and str(look) in Ro.SINGLE: import dual as DU_; v=DU_.officer(files,made,ROOT)
            elif q[-1]=='pistol' and st_ in 'klnt': v=idle_tree('pistol',2 if st_=='t' else 1)
            if v: out[i]='..\\..\\..\\%s\\soldiers\\%s\\%s'%(GUID,v,v)
    if str(look) in Ro.DUAL:
        i=next((i for i,y in enumerate(out) if '\\v_smg_' in y),None)
        if i is None: i=next(i for i,y in enumerate(out) if y.lower().endswith('weapons\\rifle\\rifle') or '\\v_rifle' in y); out.insert(i,P(TR.tree(files,made,ROOT,'sub_machine_guns','a')))
        
        if str(look) in Ro.ALWAYS: out[i]=P(two_guns())
        else: out.insert(i+1,P(smg_two(out[i].split('\\')[-1])))
        for g_ in ('german\\weapons\\smg_mp40\\smg_mp40','german\\weapons\\smg_mp44\\smg_mp44'):
            if not any(('smg_mp40' if 'mp40' in g_ else 'smg_mp44') in y.lower().split('\\')[-1] for y in out): out.append('..\\..\\..\\'+g_)
    files[d+name+'.abp']=('model =\r\n{\r\n'+''.join('\t"%s",\r\n'%x.replace('\\','\\\\') for x in out)+'}\r\n').encode('latin1')
    mb='german/soldiers/grenadier/grenadier' if new else base; mn=mb.split('/')[-1]   # markers that belong to that animation set
    for x in ('mua','muax','sua'):
        f='/tmp/bs/art/armies/%s.%s'%(mb,x); f=f if os.path.exists(f) else (OWN[mn]+'.'+x if mn in OWN else None)
        if f: files[d+name+'.'+x]=open(f,'rb').read()
    return name
TREE=json.load(open(R+'tree.json'))
def heads():
    """the game's own heads and hands with blond hair; same shapes, same blinking"""
    H_='/tmp/bh/w/art/armies/common/base/basehead/basehead.'
    for q,D in V_.SETS.items():
        n='v_head_'+q; b=open(H_+'rgm','rb').read()
        for h,c in D.items():
            open('/tmp/_r.rgm','wb').write(b); b=m.retarget('/tmp/_r.rgm','art\\armies\\common\\base\\basehead\\base_head_%s_dif'%h,W(ROOT)+'tex\\head_%s_%s_dif'%(h,c)); p=ROOT+'tex/head_%s_%s_dif.rgt'%(h,c)
            if p not in files: tex.write(V_.headtex(h,c),'/tmp/bh/w/art/armies/common/base/basehead/base_head_%s_dif.rgt'%h,'/tmp/_t3.rgt','tool:'+W(p)[:-4]+'.tga'); files[p]=open('/tmp/_t3.rgt','rb').read()
        files[ROOT+n+'/'+n+'.rgm']=b
        for x in ('rgo','rga','mua','muax','sua'): files[ROOT+n+'/'+n+'.'+x]=open(H_+x,'rb').read()
def figure_heads():
    """men with a fixed head: the leaders (own face) and the SA men without a cap. Whatever head the game picks, it is this one"""
    import faces as FC_,hair2 as H2,headreal as HR_,variants as V; from rgmio import Rgm as RG; H_='/tmp/bh/w/art/armies/common/base/basehead/basehead.'
    for q in list(FC_.KIND)+list(FIX):
        n='v_head_'+q; b=open(H_+'rgm','rb').read(); p=ROOT+'tex/head_fig_%s_dif.rgt'%q; fig=q in FC_.KIND; tn=FC_.KIND[q][0] if fig else FIX[q][0]
        im=FC_.headtex(q) if fig else H2.sides(V.headtex(*FIX[q]),*FIX[q],'m')
        if fig: r=RG(b,HR_.HK[tn]); r.setpos(np.arange(r.nv),FC_.morph(q,r.pos())); b=r.out()
        tex.write(im,H_[:-9]+'base_head_%s_dif.rgt'%tn,'/tmp/_t3.rgt','tool:'+W(p)[:-4]+'.tga'); files[p]=open('/tmp/_t3.rgt','rb').read()
        open('/tmp/_r.rgm','wb').write(b); files[ROOT+n+'/'+n+'.rgm']=m.retarget('/tmp/_r.rgm','art\\armies\\common\\base\\basehead\\base_head_%s_dif'%tn,W(ROOT)+'tex\\head_fig_%s_dif'%q)
        o=open(H_+'rgo','rb').read(); L=ck.parse(o); to={'01':b'_set_head_01_common','07':b'_set_head_07_common','10':b'_set_head_10_german','11':b'_set_head_11_common','12':b'_set_head_12_german'}[tn]; c=[0]
        def f(X,inb):
            for e in X:
                if e[0]==b'FOLD': f(e[5],inb or e[1]==b'BBPC')
                elif inb and e[1]==b'BBPD' and b'_set_head_' in e[5]: k=re.sub(rb'_set_head_\d\d_[a-z]{6}',to,e[5]); assert len(k)==len(e[5]); e[5]=k; c[0]+=1
        f(L,False); assert c[0]>20,c; files[ROOT+n+'/'+n+'.rgo']=o[:36]+ck.ser(L)
        for x in ('rga','mua','muax','sua'): files[ROOT+n+'/'+n+'.'+x]=open(H_+x,'rb').read()
BOX=((548,30,990,490),(268,524,497,751))
def _balken(cx,cy,R,w,g,e):
    """late German cross, only the white edges: half length, half width of the bar, thickness of the edge"""
    A=np.zeros((1024,1024),np.float32)
    for sx in(-1,1):
        for sy in(-1,1):
            for Q in (((w,w),(R,w),(R,w+e),(w,w+e)),((w,w),(w+e,w),(w+e,R),(w,R))): cv2.fillPoly(A,[np.int32([(cx+sx*x,cy+sy*y) for x,y in Q])],1.,cv2.LINE_AA)
    return A
def _star(cx,cy,R,ring=False):
    """five-pointed star, drawn upside down like everything on these sheets"""
    A=np.zeros((1024,1024),np.float32); S=R*.80 if ring else R; P=[(cx+(S if k%2==0 else S*.382)*np.sin(k*np.pi/5),cy+(S if k%2==0 else S*.382)*np.cos(k*np.pi/5)) for k in range(10)]; cv2.fillPoly(A,[np.int32(P)],1.,cv2.LINE_AA)
    if ring: cv2.circle(A,(int(cx),int(cy)),int(R*.93),1.,int(R*.11),cv2.LINE_AA)
    return A
def badge():
    """vehicle markings, one fixed sheet per army (the game reads them as a stencil and paints them itself): Ostheer thick cross, OKW thin late cross, stars for the Allies. A little larger than the game's own"""
    import anym; G2='/tmp/bh/w/art/armies/'; BIG,SM=(767,253,250),(384,641,126)
    n=cv2.GaussianBlur(np.random.RandomState(4).normal(0,1,(1024,1024)).astype(np.float32),(0,0),3); n/=n.std(); worn=np.where(n>2.1,.4,1.)
    S={'ost':(G2+'german/badges/default_dif.rgt',lambda c,s:_balken(*c,250 if s else 124,62 if s else 32,0,74 if s else 36)),'okw':(G2+'west_german/badges/default_dif.rgt',lambda c,s:_balken(*c,250 if s else 124,74 if s else 38,0,34 if s else 18)),
       'usf':('/tmp/aef1/ArtAEF__art__armies__aef__badges__default_dif.rgt',lambda c,s:_star(*c,250 if s else 124,not s)),'sov':('/tmp/aef1/sov_default_dif.rgt',lambda c,s:_star(*c,250 if s else 124)),'uk':('/tmp/aef1/ArtBritish__art__armies__british__badges__default_dif.rgt',lambda c,s:_star(*c,250 if s else 124,True))}; V=[]
    for k,(f,draw) in S.items():
        t=anym.tex(f)[...,:3].astype(np.float32); o=t.copy(); o[:,:250]=0   # no stripes in the player's colour
        for (cx,cy,r),s in ((BIG,1),(SM,0)): o[max(0,cy-r-3):cy+r+3,cx-r-3:cx+r+3]=0; o+=(draw((cx,cy),s)*228*worn)[...,None]
        o=o.clip(0,255).astype(np.uint8); V+=[t.astype(np.uint8),o]; name='okw_badge_dif' if k=='okw' else 'badge_%s_dif'%k; tex.write(o,G2+'german/badges/default_dif.rgt','/tmp/_t3.rgt','tool:'+W(ROOT)+'tex\\%s.tga'%name); files[ROOT+'tex/%s.rgt'%name]=open('/tmp/_t3.rgt','rb').read()
    cv2.imwrite('/tmp/badge.png',np.vstack([np.hstack([cv2.resize(v,(380,380),interpolation=cv2.INTER_AREA)[::-1] for v in V[i::2]]) for i in(0,1)]))
def marks():
    """vehicles with signs in fixed colours: list of models (the game's vehicle where it is + the signs), signs, five sheets"""
    import marks as MA,marksheet as MS,posixpath,glob; V='art/armies/%s/vehicles/'%GUID; tpl=R+NRM['h']; p=V+'marks/'; w=json.load(open('/tmp/wanted_marks.json')); n=0
    for k in sorted({a for _,a in w.values()}):
        c,a=MS.make(k); MS.rgt(c,a,'/tmp/_m.rgt','tool:'+W(p)+k+'_dif.tga',tpl); files[p+k+'_dif.rgt']=open('/tmp/_m.rgt','rb').read()
    files[p+'plain_nrm.rgt']=flat(NRM['h'],[(0,0,1024,1024)])
    for x,v in (('plain_gls',70),('plain_spc',26)): plainfmt(np.full((1024,1024,3),v,np.uint8),p+x+'.rgt')
    for name,(v,a) in sorted(w.items()):
        g,o,info=MA.build(v,a,W(V),name); assert info,name; d=V+name+'/'+name; files[d+'.rgm']=g; files[d+'.rgo']=o; n+=len(info)
        t=open(MA.VA+v+'.abp',encoding='latin1').read(); t=re.sub(r'--[^\n]*','',t); i=t.lower().index('model'); j=t.index('{',i); e=t.index('}',j); L=[x.replace('\\\\','/').replace('\\','/') for x in re.findall(r'"([^"]+)"',t[j:e])]; base=posixpath.dirname('art/armies/'+v); out=[]
        assert v.split('/')[-1] in [x.lower() for x in L],(v,L)
        for x in L: y=posixpath.normpath(posixpath.join(base,x)); assert y.lower().startswith('art/armies/'),y; out.append('..\\..\\..\\'+y[11:].replace('/','\\'))
        out.append(name); files[d+'.abp']=(t[:i]+'model =\r\n{\r\n'+''.join('\t"%s",\r\n'%x.replace('\\','\\\\') for x in out)+t[e:]).encode('latin1')
    print('signs:',len(w),'vehicles',n,'parts')
def solid():
    """hidden men are drawn see-through by the soldier material; the material of weapons and objects stays solid. Same textures, same vertices, nothing else changes"""
    c=[0,0]
    for p in [p for p in files if p.endswith('.rgm')]:
        b=files[p]; L=ck.parse(b); a=b'\x0c\0\0\0coh2_soldier'; z=b'\x0b\0\0\0coh2_object'
        def f(X,mt):
            for e in X:
                if e[0]==b'FOLD': f(e[5],mt or e[1]==b'MTRL')
                elif mt and e[1]==b'INFO' and a in e[5]: e[5]=e[5].replace(a,z); c[0]+=1
        f(L,False); o=b[:36]+ck.ser(L); assert a not in o,p; files[p]=o; c[1]+=1
    print('solid when hidden:',c[0],'materials in',c[1],'models')
def wanted():
    """(look, animator) of every man, from the squads as they are in the pack"""
    return [tuple(x) for x in json.load(open('/tmp/wanted.json'))]
if __name__=='__main__':
    heads(); figure_heads(); badge()
    for l,a in wanted(): soldier(l,a)
    TR.tree(files,made,ROOT,'rifle_new','a'); TR.shells(files,ROOT)   # for the soldiers of all armies (tuning pack: newmotiontree / completemotiontree) and the barrages
    info={GUID+'.info':('hidden = false\r\nname = "%s"\r\ndescription = "Uniforms for COH2 V+ Mod. This item only holds the art; it does nothing without the mod."\r\ndependencies = \r\n{\r\n}\r\n'%m.NAME).encode()}
    marks(); solid()
    m.sga(OUT_,files,info); print(OUT_,os.path.getsize(OUT_),len(files),'files;',len([x for x in made if x[0]=='u']),'soldiers;',sorted(x for x in made if x[0]!='u'))
