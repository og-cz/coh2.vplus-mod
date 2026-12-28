"""1.8.4: every German vehicle and gun twice, once in grey for OKW and once in dunkelgelb for Ostheer, each a model of its own with its own thin cross; leaves for the wheeled anti-tank guns.
Shape, bones, movement, wrecks and sounds are the game's own files; only the paint picture is changed and the place where the game would print the player's own sign is moved to an empty corner of that sheet."""
import sys,os,re,struct,json,copy,posixpath,pickle,numpy as np,cv2; sys.path[:0]=['/work','/work/asset']
import skin185 as SKN,decals186 as D186
import marks as MA,marksheet as MS,tex,paint184 as PT,trees169 as TR; ck=MA.ck; SRC='/tmp/m184/art/armies/'; MA.VA=SRC
ME='7e3d90b4c15a4f86a2d85b0f9c61e7d3'; ROOT='art/armies/%s/vehicles/'%ME; W=lambda s:s.replace('/','\\'); files={}; tex.bc1=PT.bc1
G,K='german/vehicles/','west_german/vehicles/'
#   model: (place, OKW paint, Ostheer paint)
VEH={'tiger':(G,'grey','desert'),'panther_ausf_g':(K,'blue','lbrown'),'king_tiger_sdkfz_182':(K,'black','dbrown'),'jagdtiger':(K,'blue','metal'),'sturmtiger':(K,'grey','desert'),'hetzer':(K,'light','metal'),'jagdpanzer_iv_sdkfz_162':(K,'blue','dbrown'),'stug_iii':(G,'grey','lbrown'),
 'panzer_iv_sdkfz_ausf_i':(K,'blue','desert'),'ostwind_flak_panzer':(G,'light','metal'),'brummbar':(G,'light','dbrown'),'elefant':(G,'black','desert'),'panzer_ii_luchs_sdkfz_123':(K,'black','lbrown'),'puma_sdkfz_234':(K,'blue','metal'),'sdkfz_222':(G,'grey','dbrown'),'sdkfz_250':(G,'light','metal'),
 'halftrack':(G,'grey','lbrown'),'halftrack_sdkfz_251':(K,'black','desert'),'halftrack_sdkfz_251_flak':(K,'blue','dbrown'),'halftrack_sdkfz_251_infrared':(K,'grey','desert'),'panzerwerfer':(G,'black','metal'),'opel_blitz':(G,'light','lbrown'),'sws_halftrack':(K,'blue','dbrown'),'goliath':(G,'grey','desert'),'kubelwagen':(K,'kub','kubw')}
#   gun: (place of the model, OKW, Ostheer, what is paint)
GUN={'pak40':('german/weapons/antitank_75mm_pak40/antitank_75mm_pak40','blue','desert',None),'pak43':('german/weapons/antitank_88mm_pak43/antitank_88mm_pak43','light','metal',None),'lefh18':('german/weapons/artillery_105mm_lefh18/artillery_105mm_lefh18','grey','lbrown',None),
 'grw34':('german/weapons/granatwerfer_34/granatwerfer_34','grey','dbrown',None),'pak36':('soviet/weapons/antitank_45mm_m1942/antitank_45mm_m1942','black','dbrown','green'),'m120':('soviet/weapons/mortar_120mm_m1938/mortar_120mm_m1938','blue','metal','green'),'grw36':('aef/weapons/m1_81mm_mortar/m1_81mm_mortar','grey','dbrown','green'),
 'leig18':('west_german/weapons/le_ig_18_inf_support_gun/le_ig_18_inf_support_gun','light','metal',None),'rak43':('west_german/weapons/raketenwerfer/raketenwerfer','grey','lbrown',None),'flak38':('west_german/structures/flak_gun_emplacement/flak_gun_emplacement','blue','dbrown','blue')}
#   guns of Ironside: new paint on the plain copies of 1.8.3 (same file names)
IRON={'pak38':('black','metal'),'sfh18':('light','desert'),'88':('blue','lbrown'),'mg08':('black','dbrown')}
LEAF={'%s_%s'%(g_,a_):0 for g_ in 'pak40 pak36 rak43 pak43 leig18 lefh18'.split() for a_ in('okw','ost')}   # painted guns that also get leaves
OTHER={'m1_57':'aef/weapons/m1_57mm_antitank_gun/m1_57mm_antitank_gun','pack75':'aef/weapons/m1_75mm_pack_howitzer/m1_75mm_pack_howitzer'}   # guns that keep their model, the list only gets the leaves
SOVG={'sov45':GUN['pak36'][0],'zis3':'soviet/weapons/artillery_76mm_zis3/artillery_76mm_zis3','ml20':'soviet/weapons/artillery_152mm_ml20/artillery_152mm_ml20','b4':'soviet/weapons/artillery_203mm_b4/artillery_203mm_b4','m120':GUN['m120'][0]}   # Soviet guns, own copy in 4BO green
IRSOV={'vps_zis2':('sov_zis2','zis2'),'vps_m30':('sov_m30','m30')}
OWN={'sfh18_okw':('iron/de_sfh18/de_sfh18','vplus183_gr_sfh18'),'sfh18_ost':('iron/de_sfh18/de_sfh18','vplus183_ge_sfh18'),'m30':('iron/sov_m30/sov_m30','vplus183_vps_m30'),'m2a1':('iron/us_105mm_m2a1/us_105mm_m2a1','vplus182_us_105mm_m2a1'),'m114':('iron/us_155mm_m114/us_155mm_m114','vplus182_us_155mm_m114'),'bl55':('iron/br_55in_mk3/br_55in_mk3','vplus182_br_55in_mk3'),'bs3':('iron/sov_bs3/sov_bs3','vplus182_sov_bs3'),'pdr17':('iron/br_17_pdr/br_17_pdr','vplus182_br_17_pdr'),
 'pak38_okw':('iron/de_pak38/de_pak38','vplus183_gr_pak38'),'pak38_ost':('iron/de_pak38/de_pak38','vplus183_ge_pak38'),'m5':('iron/us_3in_m5/us_3in_m5','vplus182_us_3in_m5'),'zis2':('iron/sov_zis2/sov_zis2','vplus183_vps_zis2'),'ob25':('iron/sov_ob25/sov_ob25','vplus182_sov_ob25')}
nm=lambda e:e[3].rstrip(b'\0').decode('latin1')
def retex(L,m):
    c={}
    def f(X):
        for e in X:
            if e[1]==b'TSET' and nm(e).lower() in m:
                o=nm(e); n=m[o.lower()]; e[3]=n.encode()+b'\0'; p=e[5][0]; k=struct.unpack_from('<I',p[5])[0]; t=p[5][4:4+k].decode('latin1').replace(o,n).encode(); p[5]=struct.pack('<I',len(t))+t+p[5][4+k:]; c[o]=c.get(o,0)+1
            elif e[1]==b'\0VAR':
                d=e[5]; a=struct.unpack_from('<I',d)[0]; ty,k=struct.unpack_from('<2I',d,4+a); v=d[12+a:12+a+k].rstrip(b'\0').decode('latin1')
                if v.lower() in m: q=m[v.lower()].encode()+b'\0'; e[5]=d[:4+a]+struct.pack('<2I',ty,len(q))+q; c[v]=c.get(v,0)+100
            elif e[0]==b'FOLD': f(e[5])
    f(L); assert all(x>100 and x%100==1 for x in c.values()) and len(c)==len(m),(c,m)
def nosign(L):
    """second texture place (player's sign) -> the empty corner of the sign sheet that the game itself uses for parts without a sign"""
    u4=MA.enc(np.array([[.31,.065]]))[0]; u8=np.array([.31,.065],'<f4').tobytes(); n=0
    def f(X):
        nonlocal n
        for t in X:
            if t[1]==b'TRIM' or t[1]==b'MRGM':
                c=t[5][0]; d=bytearray(c[5])
                if t[1]==b'TRIM': k=struct.unpack_from('<I',d)[0]; E=[struct.unpack_from('<3I',d,4+12*i) for i in range(k)]; q=4+12*k; nv,st=struct.unpack_from('<2I',d,q); vo=q+8; o=MA.off(E,9,0)
                else:
                    q=5; k=struct.unpack_from('<I',d,1)[0]
                    for _ in range(k): z=q+4+2*struct.unpack_from('<I',d,q)[0]; q=z+17+struct.unpack_from('<I',d,z+13)[0]
                    k=struct.unpack_from('<I',d,q)[0]; E=[struct.unpack_from('<3I',d,q+4+12*j) for j in range(k)]; nv,st=struct.unpack_from('<2I',d,q+4+12*k); vo=q+12+12*k; o=MA.off(E,9,1)
                if o is None: continue
                V=np.frombuffer(bytes(d[vo:vo+nv*st]),np.uint8).reshape(nv,st).copy(); w=np.frombuffer(u8,np.uint8) if o[1]==3 else u4; V[:,o[0]:o[0]+len(w)]=w; d[vo:vo+nv*st]=V.tobytes(); c[5]=bytes(d); n+=nv
            elif t[0]==b'FOLD': f(t[5])
    f(L); return n
def abp_list(v,first,more):
    """the model list of the game's unit with its first entry (itself) replaced"""
    p=SRC+v+'.abp'; base=posixpath.dirname('art/armies/'+v); me=v.split('/')[-1]
    if not os.path.exists(p): return ('model =\r\n{\r\n'+''.join('\t"%s",\r\n'%x.replace('\\','\\\\') for x in [first]+more)+'}\r\n').encode()
    t=open(p,encoding='latin1').read(); t=re.sub(r'--[^\n]*','',t); i=t.lower().index('model'); j=t.index('{',i); e=t.index('}',j); L=[x.replace('\\\\','/').replace('\\','/') for x in re.findall(r'"([^"]+)"',t[j:e])]; out=[]; hit=0
    for x in L:
        y=posixpath.normpath(posixpath.join(base,x)); assert y.lower().startswith('art/armies/'),y
        if y.lower()=='art/armies/'+v.lower(): out.append(first); hit+=1
        else: out.append('..\\..\\..\\'+W(y[11:]))
    assert hit==1,(v,L); return (t[:i]+'model =\r\n{\r\n'+''.join('\t"%s",\r\n'%x.replace('\\','\\\\') for x in out+more)+t[e:]).encode('latin1')
PIC={}
def sheets_of(v):
    b=open(SRC+v+'.rgm','rb').read(); T=[x.decode('latin1') for x in sorted(set(re.findall(rb'GENERIC:([\w\\]+_dif)',b)))]; return [t for t in T if not re.search('wreck|default|ammunition|tex_ax|pm41',t.split('\\')[-1].lower())]
def pic_of(t):
    f=SRC+t.replace('\\','/')[11:]+'.rgt'
    if os.path.exists(f): return f
    f=SKN_TR.get(t.split('\\')[-1].lower()); return f
SKN_TR={x[:-4].lower():os.path.join(d,x) for d,_,X in os.walk('/tmp/nrm/art/armies/shared_textures') for x in X if x.endswith('_dif.rgt') and 'skins' not in d}
def cover222(O,src,im):
    """222: the cover on the turret is canvas, not plate: its own folds, in the colour of the rolled canvas on the car"""
    H,W=im.shape[:2]; M=np.zeros((H,W),np.uint8); R=M.copy()
    for o in O:
        for u in np.asarray(o[3]):
            c=u.mean(0)
            if o[0]=='GEO_Turret' and .7535<c[0]<.9445 and .7485<c[1]<.949: cv2.fillPoly(M,[np.int32(np.round(u*[W,H]))],255)
            if 'CanvasRoll' in o[0]: cv2.fillPoly(R,[np.int32(np.round(u*[W,H]))],255)
    f=src[...,:3].astype(np.float32); q=np.median(im[...,:3][R>0],0).astype(np.float32); y=f.mean(2); k=q*np.clip(y/np.median(y[M>0]),.15,1.5)[...,None]
    a=cv2.GaussianBlur(cv2.dilate(M,np.ones((3,3),np.uint8)),(0,0),1.)[...,None]/255.; im=im.copy(); im[...,:3]=np.clip(im[...,:3]*(1-a)+k*a,0,255).astype(np.uint8)
    # the rolls are the same canvas as the cover: same colour, without the bright bands of the sheet, folds and straps stay
    b=cv2.GaussianBlur(cv2.dilate(R,np.ones((3,3),np.uint8)),(0,0),1.)[...,None]/255.; w=(R>0).astype(np.float32); lo=cv2.GaussianBlur(y*w,(0,0),26)/(cv2.GaussianBlur(w,(0,0),26)+1e-3); d=np.clip(y/np.maximum(lo,4),.35,1.35)
    d=np.where(d>1,1+(d-1)*.4,d)*np.clip(lo/np.median(lo[R>0]),.6,1.6)**.15; k=q*np.clip(d,.35,1.18)[...,None]; im[...,:3]=np.clip(im[...,:3]*(1-b)+k*b,0,255).astype(np.uint8); return im
def job(a):
    """all sheets of one model in one paint"""
    name,v,m,kind,ar,cond,camo,gun=a; O=SKN.parts(tris(v)[0],m); out={}
    for t in sheets_of(v):
        f=pic_of(t)
        if not f: continue
        im=SKN.skin(O,m,t.split('\\')[-1].lower(),PT.load(f),kind,ar,cond,camo,None,gun)
        if im is not None and m=='sdkfz_222': im=cover222(O,PT.load(f),im)
        if im is not None: out[t]=np.ascontiguousarray(im)
    return name,out
READY={}
def model(v,name,more=()):
    """painted copy of a game model"""
    b=open(SRC+v+'.rgm','rb').read(); L=ck.parse(b); m={}
    for i,t in enumerate(sheets_of(v)):
        im=READY[name].get(t)
        if im is None: print('   not painted',name,t); continue
        n=W(ROOT)+name+'\\'+name+('' if i==0 else '_%d'%i)+'_dif'; tex.write(im,pic_of(t),'/tmp/_a.rgt','tool:'+n+'.tga'); files[n.replace('\\','/')+'.rgt']=open('/tmp/_a.rgt','rb').read(); m[t.lower()]=n; PIC[name,t]=im
    assert m,v; retex(L,m); ns=nosign(L); d=ROOT+name+'/'+name; files[d+'.rgm']=b[:36]+ck.ser(L)
    for x in('rgo','rga','rpb','mua','muax','sua'):
        if os.path.exists(SRC+v+'.'+x): files[d+'.'+x]=open(SRC+v+'.'+x,'rb').read()
    files[d+'.abp']=abp_list(v,name,list(more)); return ns
def cross_sheet(k):
    """OKW: black cross, narrow bars, fine white edge. Ostheer: a little wider bars, stronger white edge. Both slimmer than before"""
    s=MS.Sheet(); (bx,by,_),(sx,sy,_)=MS.BIG,MS.SM; w,e=((.150,.085) if k=='okw' else (.185,.125)); MS.orig(s,'west_german' if k=='okw' else 'german',MS.W)
    for x,y,R in((bx,by,236),(sx,sy,116)): s.poly([MS.cross(x,y,R,R*(w+.02))],MS.BLK); s.poly(MS.edges(x,y,R,R*w,R*e),MS.W)
    return s
def sheets():
    from mkasset3 import R,NRM,flat,plainfmt
    import mkasset3 as M3; tpl=R+NRM['h']; p=ROOT+'marks/'; mk0=MS.Sheet
    for k in('okw','ost'):
        c,a=D186.make(k); MS.rgt(c,a,'/tmp/_a.rgt','tool:'+W(p)+k+'_dif.tga',tpl); files[p+k+'_dif.rgt']=open('/tmp/_a.rgt','rb').read(); cv2.imwrite('/tmp/p184/m_%s.png'%k,np.dstack([c,a]))
    l=cv2.imread('/tmp/p184/leaf.png',-1); MS.rgt(l[...,:3].copy(),l[...,3].copy(),'/tmp/_a.rgt','tool:'+W(p)+'leaf_dif.tga',tpl); files[p+'leaf_dif.rgt']=open('/tmp/_a.rgt','rb').read()
    files.update({q.replace(M3.GUID,ME):v for q,v in M3.files.items()}); M3.files.clear(); files[p+'plain_nrm.rgt']=flat(NRM['h'],[(0,0,1024,1024)])
    for x,v in(('plain_gls',70),('plain_spc',26)): plainfmt(np.full((1024,1024,3),v,np.uint8),p+x+'.rgt'); files[p+x+'.rgt']=M3.files.pop(p+x+'.rgt')
def mel(r):
    d=r.d; q=5; n=struct.unpack_from('<I',d,1)[0]
    for _ in range(n): z=q+4+2*struct.unpack_from('<I',d,q)[0]; q=z+17+struct.unpack_from('<I',d,z+13)[0]
    E=[struct.unpack_from('<3I',d,q+4+12*j) for j in range(struct.unpack_from('<I',d,q)[0])]; return MA.off(E,8,1)
def tris(v):
    """all triangles of the whole gun with the bone they hang on"""
    b=open(SRC+v+'.rgm','rb').read(); L=ck.parse(b); md={}
    for e in next(e for e in L if e[1]==b'MODL')[5]:
        for k in (e[5] if e[1]==b'MTRL' else []):
            if k[1]==b'\0VAR' and b'diffusetex' in k[5][:20]: q_=re.search(rb'(\w+)\0$',k[5]); md[nm(e).lower()]=q_.group(1).decode('latin1').lower() if q_ else ''
    sheet=lambda x:next((md[k] for k in sorted(md,key=len,reverse=True) if k in x.lower()),'')
    S=MA.DU.skel(b); low={s[0].lower():s[0] for s in S}; out=[]; Wm={}; G_=next(e for e in next(e for e in L if e[1]==b'MODL')[5] if e[1]==b'MESH')[5][0][5]; N={MA.nm2(e):e[5] for e in G_ if e[1]==b'NODE'}
    for e in G_:
        if e[0]!=b'FOLD': continue
        for t in e[5]:
            if t[1]==b'TRIM':
                E,V,T=MA.trim(t[5][0][5]); n=struct.unpack_from('<I',T,4)[0]; I=np.frombuffer(T[16:16+2*n],'<u2').reshape(-1,3).astype(int); d=N[nm(e)]; q=0; X=[]
                for _ in range(3): l=struct.unpack_from('<I',d,q)[0]; X.append(d[q+4:q+4+l].decode('latin1')); q+=4+l
                bn=low.get(X[2].lower()); Wm[bn]=d[q:q+48]; k8=MA.off(E,8,0); out.append((nm(e),bn,V[:,:12].copy().view('<f4').astype(float)[I],MA.uvs(V,*k8)[I] if k8 else None,md.get(T[16+2*n:][4:4+struct.unpack_from('<I',T[16+2*n:])[0]].decode('latin1').lower(),'')))
            elif t[1]==b'MRGM':
                from rgmio import Rgm
                r=Rgm(b,[x for x in MA.walkm(L)].index(id(t))); tl=bytes(r.d[r.vo+r.nv*r.st:]); z=4; l=struct.unpack_from('<I',tl,z)[0]; z+=4+l; nb=struct.unpack_from('<I',tl,z)[0]; z+=4; B=[]
                for _ in range(nb): l=struct.unpack_from('<I',tl,z+96)[0]; x=tl[z+100:z+100+l].decode('latin1'); B.append(x); Wm[low.get(x.lower(),x)]=tl[z:z+48]; z+=100+l
                B=B or ['']; E8=mel(r); U8=MA.uvs(r.V,*E8) if E8 else None; P=r.pos(); bi=r.V[:,12:16].astype(int); w=r.V[:,16:20][:,[2,1,0,3]].astype(int); WW=np.zeros((r.nv,len(B)))
                for j in range(4): np.add.at(WW,(np.arange(r.nv),np.minimum(bi[:,j],len(B)-1)),w[:,j])
                for g in r.g:
                    T=r.tri(g[0])
                    if len(T):
                        D=WW[T].sum(1).argmax(1)
                        for k in np.unique(D): out.append((g[0],low.get(B[k].lower()),P[T[D==k]],U8[T[D==k]] if U8 is not None else None,sheet(nm(e)+' '+nm(t))))
    return out,Wm
def leaves(v,name,n=46,seed=5):
    """leaf bunches on the shield, the cradle and the front half of the barrel, fixed to the bone below each of them"""
    O,Wm=tris(v); O=[o for o in O if o[1] and not re.search(r'(?i)wreck|wrk|dmg|destro|branch|shell|case|round|wheel|tire|shadow|crew|ammo|debris|sandbag|orphan|crush|barrel|cannon|breech|slide|recoil|sight|scope|optic|handle|crank|lever|muzzle|rotate_wheel|elevat|tread|piston|breach|crane|suspension|vertical|drill',o[0]+' '+o[1])]; P=np.vstack([o[2] for o in O]); B=np.concatenate([[o[1]]*len(o[2]) for o in O]); C=P.mean(1); N=np.cross(P[:,1]-P[:,0],P[:,2]-P[:,0]); A=np.linalg.norm(N,axis=1); N/=A[:,None]+1e-12
    hi=np.percentile(C[:,1],99.5); top=C[:,1]; fz=np.percentile(C[:,2],99.8); r=np.random.RandomState(seed)
    sh=(np.abs(N[:,2])>.55)&(top>.42)&(np.abs(C[:,0])<1.6)&(C[:,2]>-.35)&(C[:,2]<.95); w_=A[sh].sum()
    leg=(N[:,1]>.35)&(top<hi*.75)&(C[:,2]<-.55); low_=(np.abs(N[:,1])>.35)&(top>.35)&(top<hi*.8)&(C[:,2]>-.5)&(np.abs(C[:,0])<1.6)
    out={}; k=0
    for M,num,sz in((sh,n if w_>.9 else n//2,(.24,.44)),(leg,n//4,(.20,.34)),(low_,n//5 if w_>.9 else n//2,(.20,.36))):
        i=np.flatnonzero(M)
        if not len(i): continue
        a=np.minimum(A[i],np.percentile(A[i],97)); ok=[]
        for j in r.choice(i,num*6,p=a/a.sum()):
            w=r.rand(2); w=w if w.sum()<1 else 1-w; c=P[j,0]+w[0]*(P[j,1]-P[j,0])+w[1]*(P[j,2]-P[j,0])
            if any(np.linalg.norm(c-q)<sz[0]*.42 for q in ok): continue
            ok.append(c); s=r.uniform(*sz); f=N[j].copy(); f=f if (f[2]>0 if M is sh else f[1]>0) else -f   # only on the enemy's side of the shield, on top elsewhere
            f=f+r.normal(0,.33,3); f/=np.linalg.norm(f); t=np.cross(f,[0,1,0]) if abs(f[1])<.9 else np.array([1.,0,0]); t/=np.linalg.norm(t); u=np.cross(t,f); an=r.uniform(0,2*np.pi); t,u=t*np.cos(an)+u*np.sin(an),u*np.cos(an)-t*np.sin(an)
            c=c+f*r.uniform(.025,.075); q=[c-t*s/2-u*s/2,c+t*s/2-u*s/2,c+t*s/2+u*s/2,c-t*s/2+u*s/2]; cc=r.choice(4,p=[.32,.32,.24,.12]); x,y=cc%2*.5,cc//2*.5; uv=[(x+.004,y+.496),(x+.496,y+.496),(x+.496,y+.004),(x+.004,y+.004)]
            T=[(0,1,2),(0,2,3)]; out.setdefault(B[j],[]).extend([([q[z] for z in t3],[uv[z] for z in t3]) for t3 in T+[(a_,c_,b_) for a_,b_,c_ in T]]); k+=1
            if len(ok)==num: break
    pc=[('leaf',bn,np.array([x[0] for x in L_]),np.array([x[1] for x in L_])) for bn,L_ in out.items()]
    p0,o0,s0,r0=MA.pieces,MA.orient,MA.shown,MA.rules
    MA.pieces=lambda _:(pc,None,Wm); MA.orient=lambda _,pn,P_,fn:np.ones(len(P_)); MA.shown=lambda _:{}
    def rules(v_,M,label):
        a=TR.wc([[2,0,b'damage_state',b'healthy'],[2,0,b'vplus_leaves',b'on']],[0,0]); cond=[b'DATA',b'CNBP',0,b'',0,a]; t=MA.DU.gun('luger')[1]; ms=next(e for e in next(e for e in ck.parse(t) if e[1]==b'MODL')[5] if e[1]==b'MSBP'); c=copy.deepcopy(ms[5][2]); c[5]=a
        d0=MA.dtbp
        def dt(d): e_,s_,z_=d0(d); s_=dict(s_); s_['vplus_leaves']=(b'vplus_leaves',[b'off',b'on'],b'off'); return e_,s_,z_
        MA.dtbp=dt; o=r0(v_,[(n_,[copy.deepcopy(c)]) for n_,_ in M],label); MA.dtbp=d0; return o
    MA.rules=rules
    try: g,o,info=MA.build(v,'leaf',W(ROOT),name)
    finally: MA.pieces,MA.orient,MA.shown,MA.rules=p0,o0,s0,r0
    d=ROOT+name+'/'+name; files[d+'.rgm']=g.replace(b'vplus_marks',b'vplus_leavs'); files[d+'.rgo']=o; print('   leaves',name,k,'bunches on',{b_:len(x)//4 for b_,x in out.items()}); return info
def ironjob(a):
    (n,src,g,kind,ar,cond),D=a; import colours183 as C3; O=SKN.parts(tris('iron/%s/%s'%(src,src))[0],g); out={}; tmp='/tmp/_i%d'%os.getpid()
    for p,b in D.items():
        open(tmp+'b.rgt','wb').write(b); im=PT.load(tmp+'b.rgt'); t=src+p.split('/')[-1][len(n):-4]; o=SKN.skin(O,g,t,im,kind,ar,cond,0,C3.keep(src,t,*im.shape[:2]),True)
        if o is None: continue
        tex.write(o,tmp+'b.rgt',tmp+'a.rgt',W(p[:-4])); out[p]=(open(tmp+'a.rgt','rb').read(),o)
    return out
def build(only=None):
    from multiprocessing import Pool
    sheets(); tab={}; J=[]; ok=lambda n:not only or n in only
    for n,(g,_,_) in VEH.items():
        if ok(n): J+=[('pv_%s_%s'%(n,a),g+n+'/'+n,n,SKN.T[n][i],a,SKN.T[n][3+i],SKN.T[n][2] if i else 0,False) for i,a in enumerate(('okw','ost'))]
    for n,g in GUN.items():
        if ok(n): J+=[('pg_%s_%s'%(n,a),g[0],n,SKN.T[n][i],a,SKN.T[n][3+i],0,True) for i,a in enumerate(('okw','ost'))]
    J+=[('pg_%s_sov'%n,v,n,SKN.SOV[n][0],'sov',SKN.SOV[n][1],0,True) for n,v in SOVG.items() if ok(n)]
    os.makedirs('/tmp/p184/rd',exist_ok=True); rf=lambda j:'/tmp/p184/rd/'+j[0]+'_'+'_'.join(map(str,j[3:7])).replace("'",'')+'.pkl'
    for j in J:
        if os.path.exists(rf(j)): READY[j[0]]=pickle.load(open(rf(j),'rb'))
    J=[j for j in J if j[0] not in READY]; by={j[0]:j for j in J}
    with Pool(2) as p:
        for n,o in p.imap_unordered(job,J,chunksize=1): READY[n]=o; pickle.dump(o,open(rf(by[n]),'wb')); print('painted',len(READY),'/',len(J),n,flush=True)
    for n,(g,a,b) in VEH.items():
        if only and n not in only: continue
        v=g+n+'/'+n
        for arm,kind in(('okw',a),('ost',b)):
            q='pv_%s_%s'%(n,arm); mk='mv_%s_%s'%(n,arm); L=[]
            r=MA.build(v,arm,W(ROOT),mk)
            if r[2]: files[ROOT+mk+'/'+mk+'.rgm']=r[0]; files[ROOT+mk+'/'+mk+'.rgo']=r[1]; L=['..\\%s\\%s'%(mk,mk)]
            ns=model(v,q,more=L); tab[n,arm]=q; print(q,kind,'sign corners',ns,'cross parts',len(r[2]),flush=True)
    for n,(v,a,b,what) in GUN.items():
        if only and n not in only: continue
        if n+'_okw' in LEAF: leaves(v,'pl_'+n)
        for arm,kind in(('okw',a),('ost',b)): q='pg_%s_%s'%(n,arm); model(v,q,['..\\pl_%s\\pl_%s'%(n,n)] if n+'_okw' in LEAF else []); tab[n,arm]=q; print(q,kind,flush=True)
    for n,v in SOVG.items():
        if not ok(n): continue
        l='pl_pak36' if n=='sov45' else 'pl_'+n; q='pg_%s_sov'%n
        if n!='m120' and l not in {k.split('/')[-2] for k in files}: leaves(v,l)
        model(v,q,['..\\%s\\%s'%(l,l)] if n!='m120' else []); tab[n,'sov']=q
    if only: return tab
    for n,v in OTHER.items():
        l='pl_'+n; q='pc_'+n
        if l not in {k.split('/')[-2] for k in files}: leaves(v,l)
        files[ROOT+q+'/'+q+'.abp']=abp_list(v,'..\\..\\..\\'+W(v),['..\\%s\\%s'%(l,l)]); tab[n]=q
    for n,(v,a) in OWN.items():
        l='pl_'+n.split('_')[0]; q='pc_'+n
        if l not in {k.split('/')[-2] for k in files}: leaves(v,l)
        t=open('/tmp/y_t_before184/data/art/armies/soviet/soldiers/at_gun/%s.abp'%a,encoding='latin1').read(); e=t.index('}'); files[ROOT+q+'/'+q+'.abp']=(t[:e]+'\t"..\\\\%s\\\\%s",\r\n'%(l,l)+t[e:]).encode('latin1'); tab[n]=q
    old=pickle.load(open('/tmp/col/files.pkl','rb')); import colours183 as C3
    K=[(k2+g if g=='88' else pre+g,{'88':'flak_88'}.get(g,'de_'+g),g,SKN.T[g][i],a,SKN.T[g][3+i]) for g in IRON for i,(a,pre,k2) in enumerate((('okw','gr_','grau_'),('ost','ge_','gelb_')))]+[(n,src,g,SKN.SOV[g][0],'sov',SKN.SOV[g][1]) for n,(src,g) in IRSOV.items()]
    with Pool(2) as p:
        for R_ in p.imap(ironjob,[(k,{p_:v for p_,v in old.items() if p_.startswith('art/armies/%s/%s/'%(ME,k[0])) and p_.endswith('_dif.rgt')}) for k in K],chunksize=1):
            for p_,(d,o) in R_.items(): files[p_]=d; PIC[p_.split('/')[-2],p_]=o; print('iron',p_.split('/')[-1],flush=True)
    return tab
if __name__=='__main__':
    o=sys.argv[1:]; t=build(o or None); pickle.dump((files,t),open('/tmp/p184/files.pkl' if not o else '/tmp/p184/part.pkl','wb')); print(len(files),sum(map(len,files.values()))//10**6,'MB')
