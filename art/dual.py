"""an officer with an MP 40 in the right hand and a Luger in the left: the game's own submachine gun animations with a new left arm.
Aiming, firing: arm stretched out, pistol parallel to the MP 40. Ready: arm bent, pistol low in front. Reloading, prone: the game's own movement."""
import struct,re,copy,numpy as np
import mkasset as m; ck=m.ck
O_='/tmp/an1/ArtHigh__art__armies__common__weapons__%s__%s.'; LG='/tmp/kub/hi/arthighdata/art/armies/west_german/weapons/west_german_pistol_luger/west_german_pistol_luger.'
nm=lambda e:e[3].rstrip(b'\0').decode('latin1')
def walk(L,t):
    for e in L:
        if e[1]==t: yield e
        if e[0]==b'FOLD': yield from walk(e[5],t)
def skel(b): return [(nm(e),struct.unpack_from('<i',e[5])[0],np.frombuffer(e[5],'<f4',9,8).reshape(3,3).astype(float),np.frombuffer(e[5],'<f4',3,44).astype(float)) for e in walk(ck.parse(b),b'BONE')]
def q2m(q): x,y,z,w=q/np.linalg.norm(q); return np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
def m2q(R):
    t=np.trace(R); K=np.array([[R[0,0]-R[1,1]-R[2,2],0,0,0],[R[1,0]+R[0,1],R[1,1]-R[0,0]-R[2,2],0,0],[R[2,0]+R[0,2],R[2,1]+R[1,2],R[2,2]-R[0,0]-R[1,1],0],[R[2,1]-R[1,2],R[0,2]-R[2,0],R[1,0]-R[0,1],t]])/3; w,v=np.linalg.eigh(K,UPLO='L'); q=v[:,-1]; return q if q[3]>=0 else -q
def chans(x):
    n,tot=struct.unpack_from('<2I',x); q=8; o=[]
    for _ in range(n): l=struct.unpack_from('<I',x,q)[0]; a=x[q+4:q+4+l].decode('latin1'); q+=4+l; o.append([a,*struct.unpack_from('<4If',x,q)]); q+=20
    return o,x[q:]
def pose(S,x=None):
    """first moment of an animation: world rotation and place of every bone"""
    C={}; D=b''
    if x is not None: o,D=chans(x); C={c[0][5:]:c for c in o if c[0].startswith('bone:')}
    W={}; L=[]
    for n,p,r,t in S:
        R,T=r.T,t; c=C.get(n)
        if c and c[2]>0:
            f=np.frombuffer(D,'<f4',12 if c[1]==5 else 7 if c[1]==4 else 4,c[3]).astype(float); R=q2m(f[:4])
            if c[1]==5: T=f[8:11]
            if c[1]==4: T=f[4:7]
        if p>=0: P=L[p]; R,T=P[0]@R,P[0]@T+P[1]
        L.append((R,T)); W[n]=(R,T)
    return W
u=lambda v:v/np.linalg.norm(v); B='metarig_'; ARM=[B+'larm'+k for k in('upper1','upper2','lower1','lower2','palm')]; FING=[B+'larm'+k for k in('thumb1','thumb2','thumb3','index1','index2','middle1','middle2')]
def smg(ext): return open(O_%('sub_machine_guns','sub_machine_guns')+ext,'rb').read()
def pistol(ext): return open(O_%('pistol','pistol')+ext,'rb').read()
def anims(L): return {nm(e):h[5] for e in walk(L,b'ANIM') for h in walk(e[5],b'CHRC')}
_g=[]
def grip():
    """how the game's pistol lies in the hand while aiming, (the game holds it in the left one): barrel, up, place; and the fingers"""
    if _g: return _g[0]
    S=skel(pistol('rgm')); L=ck.parse(pistol('rga')); A=anims(L)
    n=['aim\\kneel\\stop\\aim\\m_center']; r=pose(S); W=pose(S,A[n[0]]); R,T=W[B+'larmpalm']; G,TG=W['pistol_bone']
    b,up,off=R.T@-G[:,0],R.T@G[:,1],R.T@(TG-T); F={}
    for f in FING: pl=S[S[[s_[0] for s_ in S].index(f)][1]][0]; F[f]=W[pl][0].T@W[f][0]
    _g.append((b,up,off,F)); return _g[0]
def rmin(a,b):
    a,b=u(a),u(b); v=np.cross(a,b); c=a@b; V=np.array([[0,-v[2],v[1]],[v[2],0,-v[0]],[-v[1],v[0],0]]); return np.eye(3)+V+V@V/(1+c) if c>-.9999 else np.eye(3)
def arm(S,W,kind):
    """new local rotations of the left arm"""
    b,up,off,F=grip(); idx={s[0]:s for s in S}; G,TG=W['submachinegun_bone']; D=u(-G[:,0]); Ch,_=W[B+'ribcage']; P0,T0=W[B+'larmupper1']; H=W[B+'head'][1]; Rs=W[B+'rarmupper1'][1]
    fwd=u(np.array([D[0],0,D[2]])); left=-np.cross([0,1.,0],fwd)
    if kind=='aim': d=D; tgt=T0+D*.45+left*.05+np.array([0,.015,0]); U=np.array([0,1.,0])-left*-.0
    else:
        d=u(fwd+np.array([0,-.55,0])-left*.10); tgt=T0+fwd*.27+left*.05+np.array([0,-.30,0]); U=np.array([0,1.,0])
    # hand: pistol barrel to d, its upper side up
    y=u(U-d*(U@d)); PW=np.stack([d,y,np.cross(d,y)],1); up_=u(up-b*(up@b)); PL=np.stack([b,up_,np.cross(b,up_)],1); RP=PW@PL.T
    wr=tgt; l1=np.linalg.norm(idx[ARM[1]][3])+np.linalg.norm(idx[ARM[2]][3]); l2=np.linalg.norm(idx[ARM[3]][3])+np.linalg.norm(idx[ARM[4]][3]); v=wr-T0; L=min(np.linalg.norm(v),(l1+l2)*.985); v=u(v); wr=T0+v*L
    a=np.arccos(np.clip((l1*l1+L*L-l2*l2)/(2*l1*L),-1,1)); pole=np.array([0,-1.,0])+left*.45-fwd*.1; pole=u(pole-v*(pole@v)); el=T0+l1*(np.cos(a)*v+np.sin(a)*pole)
    R1=rmin(P0[:,2],el-T0)@P0; z2=u(wr-el); E0=W[ARM[2]][0]; R2=rmin(E0[:,2],z2)@(R1@(P0.T@W[ARM[1]][0])@(W[ARM[1]][0].T@E0)); R2=rmin(R2[:,2],z2)@R2
    # turn of the wrist shared between lower arm and hand (rest pose of the game = no twist)
    r=pose(S); rel0=r[ARM[2]][0].T@r[ARM[4]][0]; best=min(np.linspace(-np.pi,np.pi,181),key=lambda t:np.linalg.norm(R2@rot(t)@rel0-RP)); RL2=R2@rot(best*.62); R2=R2@rot(best*.22)
    q=W[idx_parent(S,ARM[0])][0]; o={ARM[0]:q.T@R1,ARM[1]:np.eye(3),ARM[2]:R1.T@R2,ARM[3]:R2.T@RL2,ARM[4]:RL2.T@RP}; o.update(F); return o
def rot(t): c,s=np.cos(t),np.sin(t); return np.array([[c,-s,0],[s,c,0],[0,0,1.]])
def idx_parent(S,n): i=[s[0] for s in S].index(n); return S[S[i][1]][0]
def setarm(S,x,o):
    """writes the arm into an animation: one fixed rotation and place per bone, all other bones stay as they are"""
    C,D=chans(x); D=bytearray(D); T={s[0]:s[3] for s in S}; have={c[0] for c in C}
    for n,R in o.items():
        while len(D)%16: D+=b'\0'
        a=len(D); t_=T[n]
        if isinstance(R,tuple): R,t_=R
        D+=np.r_[m2q(R),t_].astype('<f4').tobytes()+struct.pack('<f',0.); 
        c=next((c for c in C if c[0]=='bone:'+n),None)
        if c is None: continue
        c[1:]=[4,1,a,a+28,c[5]]
    while len(D)%16: D+=b'\0'
    return struct.pack('<2I',len(C),len(D))+b''.join(struct.pack('<I',len(c[0]))+c[0].encode('latin1')+struct.pack('<4If',*c[1:]) for c in C)+bytes(D)
def kind(n):
    if re.search(r'reload|prone|clip_pos|offhand',n): return None
    return 'aim' if n.startswith('aim\\') else 'ready' if n.startswith('ready\\') else None
RAR=[B+'rarm'+k for k in('upper1','upper2','lower1','lower2','palm')]
def _ik(S,W,A,tgt,RP,pole):
    """arm A to the place tgt with the hand turned as RP; local rotations"""
    idx={s[0]:s for s in S}; P0,T0=W[A[0]]; l1=np.linalg.norm(idx[A[1]][3])+np.linalg.norm(idx[A[2]][3]); l2=np.linalg.norm(idx[A[3]][3])+np.linalg.norm(idx[A[4]][3]); v=tgt-T0; L=min(np.linalg.norm(v),(l1+l2)*.985); v=u(v); wr=T0+v*L
    a=np.arccos(np.clip((l1*l1+L*L-l2*l2)/(2*l1*L),-1,1)); pole=u(pole-v*(pole@v)); el=T0+l1*(np.cos(a)*v+np.sin(a)*pole); R1=rmin(P0[:,2],el-T0)@P0; z2=u(wr-el); E0=W[A[2]][0]; R2=rmin(E0[:,2],z2)@(R1@(P0.T@E0)); R2=rmin(R2[:,2],z2)@R2
    r=pose(S); rel0=r[A[2]][0].T@r[A[4]][0]; b_=min(np.linspace(-np.pi,np.pi,181),key=lambda t:np.linalg.norm(R2@rot(t)@rel0-RP)); RL2=R2@rot(b_*.62); R2=R2@rot(b_*.22)
    q=W[idx_parent(S,A[0])][0]; return {A[0]:q.T@R1,A[1]:np.eye(3),A[2]:R1.T@R2,A[3]:R2.T@RL2,A[4]:RL2.T@RP},wr
def arms2(S,W,kind):
    """1.8.4: both guns point to where the MAN looks (before: to where the barrel of the normal carrying pose pointed, across the chest, so the left arm hung down). Both elbows bent, one gun left, one right"""
    b,up,off,F=grip(); G,TG=W['submachinegun_bone']; H,TH=W[RAR[4]]; rel=G.T@H; p=G.T@(TH-TG); Tl,Tr=W[ARM[0]][1],W[RAR[0]][1]; Y=np.array([0,1.,0]); left=Tl-Tr; left=u(np.array([left[0],0,left[2]])); fwd=u(np.cross(Y,left)); D=u(-G[:,0])
    if kind=='aim': d=D if D@fwd>.35 else fwd; dl=dr=d; h=u(np.array([d[0],0,d[2]])); side=u(np.cross(Y,h)); side=side if side@left>0 else -side; m_=(Tl+Tr)/2; w_=min(max(abs((Tl-Tr)@side)/2,.19),.22); tl=m_+h*.36+Y*(-.20+d[1]*.35)+side*w_; tr=m_+h*.34+Y*(-.20+d[1]*.35)-side*w_   # 1.8.8: both guns side by side, none ahead of the other
    else: d=u(fwd-Y*.30); dl=u(d+left*.10); dr=u(d-left*.10); m_=(Tl+Tr)/2; w_=np.linalg.norm((Tl-Tr)*np.array([1,0,1]))/2; tl=m_+fwd*.24-Y*.32+left*(w_+.05); tr=m_+fwd*.24-Y*.32-left*(w_+.05)
    y=u(Y-dl*(Y@dl)); PW=np.stack([dl,y,np.cross(dl,y)],1); up_=u(up-b*(up@b)); PL=np.stack([b,up_,np.cross(b,up_)],1); o,_=_ik(S,W,ARM,tl,PW@PL.T,-Y+left*.55-fwd*.45); o.update(F)
    y=u(Y-dr*(Y@dr)); G2=np.stack([-dr,y,np.cross(-dr,y)],1); q,wr=_ik(S,W,RAR,tr,G2@rel,-Y-left*.55-fwd*.45); o.update(q); C,Tc=W[B+'ribcage']; o['submachinegun_bone']=(C.T@G2,C.T@(wr-G2@p-Tc)); return o
def rga():
    b=smg('rga'); L=ck.parse(b); S=skel(smg('rgm')); c={'aim':0,'ready':0,None:0}
    for e in walk(L,b'ANIM'):
        h=next(walk(e[5],b'CHRC'),None)
        if h is None: continue
        k=kind(nm(e)); names={x[0] for x in chans(h[5])[0]}
        if k and 'bone:submachinegun_bone' in names and 'bone:'+ARM[0] in names: h[5]=setarm(S,h[5],arms2(S,pose(S,h[5]),k)); c[k]+=1
        else: c[None]+=1
    print('two guns: animations',c); return b[:36]+ck.ser(L)
KEEP=re.compile(rb'art\\armies\\west_german\\weapons\\west_german_pistol_luger\\west_german_pistol_luger(?:_\w+)?|weapons\\german\\luger_pistol\\luger_fire(?:_distant)?|luger_target')
def ren(b):
    """names of its own for everything (else the game mixes it with the officer's normal Luger); pictures and sounds keep theirs"""
    f=lambda x:x.replace(b'luger',b'lugel').replace(b'Luger',b'Lugel').replace(b'pistol_state',b'pistol_statl').replace(b'pistol_tracer',b'pistol_tracel'); o=[];q=0
    for m_ in KEEP.finditer(b): o+=[f(b[q:m_.start()]),m_.group()]; q=m_.end()
    return b''.join(o+[f(b[q:])])
def left_pistol():
    """the game's Luger with everything on it fixed to the left hand"""
    b=open(LG+'rgm','rb').read(); L=ck.parse(b); S=skel(b); r=pose(S); PB,PT=r['pistol_bone']; HR,HT=r[B+'larmpalm']; bb,up,off,_=grip(); up_=u(up-bb*(up@bb)); loc=np.stack([-bb,up_,np.cross(-bb,up_)],1)   # pistol axes seen from the palm
    M=HR@loc@PB.T; t0=HR@off+HT; f=lambda p:(p-PT)@M.T+t0
    from rgmio import Rgm
    g=Rgm(b); g.setpos(np.arange(g.nv),f(g.pos()))
    for o_ in (20,24,28): v=(g.V[:,o_:o_+3].astype(float)/127.5-1)[:,::-1]; g.setvec(np.arange(g.nv),o_,v@M.T)
    d=bytes(g.d[:g.vo])+g.V.tobytes(); tail=bytes(g.d[g.vo+g.nv*g.st:]); i=tail.index(b'\x06\0\0\0ch_gun'); assert tail[i-96:i]; Ri=HR; bind=np.r_[HR.T.reshape(-1),HT]; inv=np.r_[HR.reshape(-1),-HR.T@HT]; n=B.encode()+b'larmpalm'; tail=tail[:i-96]+bind.astype('<f4').tobytes()+inv.astype('<f4').tobytes()+struct.pack('<I',len(n))+n+tail[i+10:]
    g.K[0][5]=d+tail; V=f(Rgm(b).pos()); c=(V.min(0)+V.max(0))/2; h=(V.max(0)-V.min(0))/2
    for e in g.K:
        if e[1]==b'BVOL' and np.abs(np.frombuffer(e[5],'<f4',3,1)).sum()>0: e[5]=e[5][:1]+np.r_[c,h].astype('<f4').tobytes()+e[5][25:]
    # markers (muzzle, cartridge case) go with the gun
    k=next(walk(g.L,b'MRKS')); x=k[5]; n_=struct.unpack_from('<I',x)[0]; q=4; o=struct.pack('<I',n_); name=B.encode()+b'larmpalm'
    for _ in range(n_):
        l=struct.unpack_from('<I',x,q)[0]; a=x[q:q+4+l]; q+=4+l; l=struct.unpack_from('<I',x,q)[0]; assert x[q+4:q+4+l]==b'pistol_bone'; q+=4+l; w=np.frombuffer(x,'<f4',12,q).astype(float); q+=48; z=x[q:q+4]; q+=4; R,t=w[:9].reshape(3,3).T,w[9:]; R2,t2=loc@R,loc@t+off; o+=a+struct.pack('<I',len(name))+name+np.r_[R2.T.reshape(-1),t2].astype('<f4').tobytes()+z
    assert q==len(x),(q,len(x)); k[5]=o
    return ren(b[:36]+ck.ser(g.L)),ren(open(LG+'rgo','rb').read())
# ---- 1.7.3: any gun for the left hand, a Luger for the right one, and one set of two-gun movements next to the normal ones ----
GUN={'luger':(LG,'pistol_bone',b'ch_gun'),'mp40':('/tmp/w1/ArtHigh__art__armies__german__weapons__smg_mp40__smg_mp40.','submachinegun_bone',b'ax_mp40_hull'),'stg':('/tmp/w1/ArtHigh__art__armies__german__weapons__smg_mp44__smg_mp44.','submachinegun_bone',b'submachinegun_bone')}
def _keep(b,P,f):
    o=[];q=0
    for m_ in P.finditer(b): o+=[f(b[q:m_.start()]),m_.group()]; q=m_.end()
    return b''.join(o+[f(b[q:])])
def _names(b,k):
    if k=='rluger':
        b=_keep(b,KEEP,lambda x:x.replace(b'luger',b'lugar').replace(b'Luger',b'Lugar').replace(b'pistol_tracer',b'pistol_tracar')); H=b[:36]; L=ck.parse(b); a=struct.pack('<I',12)+b'pistol_state'; z=struct.pack('<I',19)+b'submachinegun_state'
        def f(X):
            for e in X:
                if e[0]==b'FOLD': f(e[5])
                elif a in e[5]: e[5]=e[5].replace(a,z)
        f(L); return H+ck.ser(L)
    n,x=(b'mp40',b'mp4l') if k=='mp40' else (b'mp44',b'mp4m'); N,Xx=n.upper(),x.upper(); c=x[-1:]
    P=re.compile(rb'art\\armies\\(?:west_)?german\\weapons\\(?:west_german_)?smg_mp4\d(?:_\w+)?\\(?:west_german_)?smg_mp4\d(?:_\w+)?|weapons\\\w+\\mp4\d_\w+\\\w+|mp4\d_target|weapons\\german\\[\w\\]+')
    return _keep(b,P,lambda v:v.replace(n,x).replace(N,Xx).replace(b'submachinegun_state',b'submachinegun_stat'+c))
def _hold(k):
    """gun axes (barrel -x, up y) and place seen from the target bone"""
    bb,up,off,_=grip(); up_=u(up-bb*(up@bb)); loc=np.stack([-bb,up_,np.cross(-bb,up_)],1)
    if k=='luger': return B+'larmpalm',loc,off
    if k=='rluger':   # right hand: the place of the grip of the MP 40, so the same movements fit
        S=skel(pistol('rgm')); W=pose(S,anims(ck.parse(pistol('rga')))['aim\\kneel\\stop\\aim\\m_center']); G,T=W['pistol_bone']; p=G.T@(W[B+'larmpalm'][1]-T); w=np.array(RP)
        return 'submachinegun_bone',np.eye(3),w-p*np.array([1,1,-1.])
    w=np.array(RP)*np.array([1,1,-1.]); return B+'larmpalm',loc,-(loc@w)
RP=(.080,-.039,.044)   # right palm seen from the MP 40 / StG 44 (measured in the game's aiming pose)
def gun(k):
    """k: luger, mp40, stg (left hand) or rluger (right hand): the game's gun with everything on it fixed to that hand"""
    src,gb,last=GUN['luger' if k=='rluger' else k]; b=open(src+'rgm','rb').read(); L=ck.parse(b); S=skel(b); r=pose(S); PB,PT=r[gb]; tb,loc,off=_hold(k)
    S2=skel(smg('rgm')); r2=pose(S2); HR,HT=(r[tb] if tb in r else r2[tb]); M=HR@loc@PB.T; t0=HR@off+HT; f=lambda p:(p-PT)@M.T+t0
    from rgmio import Rgm
    g=Rgm(b); g.setpos(np.arange(g.nv),f(g.pos()))
    for o_ in (20,24,28): v=(g.V[:,o_:o_+3].astype(float)/127.5-1)[:,::-1]; g.setvec(np.arange(g.nv),o_,v@M.T)
    d=bytes(g.d[:g.vo])+g.V.tobytes(); tail=bytes(g.d[g.vo+g.nv*g.st:]); q=struct.pack('<I',len(last))+last; i=tail.rindex(q); bind=np.r_[HR.T.reshape(-1),HT]; inv=np.r_[HR.reshape(-1),-HR.T@HT]; n=tb.encode(); tail=tail[:i-96]+bind.astype('<f4').tobytes()+inv.astype('<f4').tobytes()+struct.pack('<I',len(n))+n+tail[i+len(q):]
    g.K[0][5]=d+tail; V=f(Rgm(b).pos()); c=(V.min(0)+V.max(0))/2; h=(V.max(0)-V.min(0))/2
    for e in g.K:
        if e[1]==b'BVOL' and np.abs(np.frombuffer(e[5],'<f4',3,1)).sum()>0: e[5]=e[5][:1]+np.r_[c,h].astype('<f4').tobytes()+e[5][25:]
    if k=='rluger':   # the model must know the bone it hangs on (else the game does not show it)
        e=next(e for e in walk(g.L,b'BONE') if nm(e)==gb); q_=next(e for e in walk(ck.parse(smg('rgm')),b'BONE') if nm(e)==tb)
        par=S2[S2[[z[0] for z in S2].index(tb)][1]][0]; pi=[z[0] for z in S].index(par); e[3]=tb.encode()+b'\0'; e[5]=struct.pack('<i',pi)+q_[5][4:]
    k_=next(walk(g.L,b'MRKS')); x=k_[5]; n_=struct.unpack_from('<I',x)[0]; q=4; o=struct.pack('<I',n_)
    for _ in range(n_):
        l=struct.unpack_from('<I',x,q)[0]; a=x[q:q+4+l]; q+=4+l; l=struct.unpack_from('<I',x,q)[0]; assert x[q+4:q+4+l]==gb.encode(),x[q+4:q+4+l]; q+=4+l; w=np.frombuffer(x,'<f4',12,q).astype(float); q+=48; z=x[q:q+4]; q+=4; R,t=w[:9].reshape(3,3).T,w[9:]; R2,t2=loc@R,loc@t+off; o+=a+struct.pack('<I',len(n))+n+np.r_[R2.T.reshape(-1),t2].astype('<f4').tobytes()+z
    assert q==len(x),(q,len(x)); k_[5]=o; a,z=b[:36]+ck.ser(g.L),open(src+'rgo','rb').read()
    return (ren(a),ren(z)) if k=='luger' else (_names(a,k),_names(z,k))
LEFTV=(b'lugel_visible',b'mp4l_visible',b'mp4m_visible')
def _dt(L,names,old=None):
    """adds switches to the list of the model"""
    import trees169 as TR; T,M=TR.nodes_of(L); D=next(x for x in M if x[1]==b'DTBP'); b=D[5]; o=4; cn=TR.cn
    for _ in range(struct.unpack_from('<I',b)[0]): o+=4+struct.unpack_from('<I',b,o)[0]
    n=struct.unpack_from('<I',b,o)[0]; add=[a for a in names if cn(a) not in b]; D[5]=b[:o]+struct.pack('<I',n+len(add))+b''.join(cn(a)+struct.pack('<I',2)+cn(b'off')+cn(b'on')+cn(b'off') for a in add)+b[o+4:]
def _low(n): return n.lower()
def _two_names(rga_):
    """names of the movements that get a new left arm"""
    L=ck.parse(rga_); S=skel(smg('rgm')); out={}
    for e in walk(L,b'ANIM'):
        h=next(walk(e[5],b'CHRC'),None); n=nm(e); kd=kind(n)
        if h is None or not kd: continue
        names={x[0] for x in chans(h[5])[0]}
        if 'bone:submachinegun_bone' in names and 'bone:'+ARM[0] in names: out[_low(n)]=(n,kd)
    return L,S,out
X_=lambda b:re.sub(rb'(?i)(submachinegu)n',rb'\1x',b)
PATHS=re.compile(rb'art\\armies\\[\w\\]+|weapons\\\w+\\[\w\\]+|mp4\d_target|luger_target')
def second(files,root,src):
    """1.7.8: a second set of movements for two guns that shares nothing with the normal one: own gun bone, own state, own names of the guns - the way the game itself keeps rifle, submachine gun and pistol apart.
    The normal set sees no gun then and stays still, this one sees the gun in the right hand ('mp4q', 'mp4r', 'lugat') and plays"""
    import trees169 as TR; n=src+'q'; g=root+src+'/'+src+'.'; o=root+n+'/'+n+'.'
    def f(b):
        b=X_(b).replace(b'sub_machine_guns',b'sub_machine_gunx'); b=re.sub(rb'mp40_visible',b'mp4q_visiblz',b); b=re.sub(rb'mp44_visible',b'mp4r_visiblz',b); return b.replace(b'_visible',b'_visiblx').replace(b'_visiblz',b'_visible')
    for x in('rgm','mua','muax','sua','rpb'):
        if g+x in files: files[o+x]=f(files[g+x])
    files[o+'rga']=f(rga()); L=ck.parse(f(files[g+'rgo'])); A=TR.ALIAS; TR.ALIAS=(('lugat_visible','mp4q_visible'),); c=TR.alias(L); TR.ALIAS=A; assert c>10,c
    files[o+'rgo']=files[g+'rgo'][:36]+ck.ser(L); print('second set',n); return n
def right(k):
    """gun for the right hand on the bone of the second set"""
    if k=='luger': a,b=gun('rluger'); return tuple(X_(x).replace(b'lugar',b'lugat').replace(b'Lugar',b'Lugat') for x in(a,b))
    n,x=(b'mp40',b'mp4q') if k=='mp40' else (b'mp44',b'mp4r'); src=GUN[k][0]; return tuple(_keep(open(src+e,'rb').read(),PATHS,lambda v:X_(v.replace(n,x).replace(n.upper(),x.upper()))) for e in('rgm','rgo'))
def always(files,root,src,dst):
    """as in 1.7.2, for men who always have two guns: only the two-gun movements, nothing to choose"""
    import trees169 as TR
    for x in ('rgm','mua','muax','sua','rpb'):
        k=root+src+'/'+src+'.'+x
        if k in files: files[root+dst+'/'+dst+'.'+x]=files[k]
    b=files[root+src+'/'+src+'.rgo']; L=ck.parse(b); A=TR.ALIAS; TR.ALIAS=(('lugar_visible','mp40_visible'),); c=TR.alias(L); TR.ALIAS=A; assert c>10,c
    files[root+dst+'/'+dst+'.rgo']=b[:36]+ck.ser(L); files[root+dst+'/'+dst+'.rga']=rga()
# ---- 1.7.3: movements of an officer on his own ----
RARM=[B+'rarm'+k for k in('upper1','upper2','lower1','lower2','palm')]
def _chest(S,W,run):
    """right arm bent, hand on the binoculars in front of the chest"""
    idx={s[0]:s for s in S}; C,Tc=W[B+'ribcage']; P0,T0=W[RARM[0]]; Tl=W[B+'larmupper1'][1]; left=u(Tl-T0); up=np.array([0,1.,0]) if not run else u(W[B+'neck1'][1]-W[B+'pelvis'][1]); up=u(up-left*(up@left)); fwd=np.cross(up,left)   # the game counts x to the right of the man
    mid=(T0+Tl)/2; wr=mid+fwd*.200-up*.262-left*.080; z=u(left*.93+up*.28-fwd*.05); y=u(fwd-z*(fwd@z)); RP_=np.stack([np.cross(y,z),y,z],1)
    l1=np.linalg.norm(idx[RARM[1]][3])+np.linalg.norm(idx[RARM[2]][3]); l2=np.linalg.norm(idx[RARM[3]][3])+np.linalg.norm(idx[RARM[4]][3]); v=wr-T0; L=min(np.linalg.norm(v),(l1+l2)*.985); v=u(v); wr=T0+v*L
    a=np.arccos(np.clip((l1*l1+L*L-l2*l2)/(2*l1*L),-1,1)); pole=-up-left*.55-fwd*.15; pole=u(pole-v*(pole@v)); el=T0+l1*(np.cos(a)*v+np.sin(a)*pole)
    R1=rmin(P0[:,2],el-T0)@P0; z2=u(wr-el); E0=W[RARM[2]][0]; R2=rmin(E0[:,2],z2)@(R1@(P0.T@E0)); R2=rmin(R2[:,2],z2)@R2; r=pose(S); rel0=r[RARM[2]][0].T@r[RARM[4]][0]; b_=min(np.linspace(-np.pi,np.pi,181),key=lambda t:np.linalg.norm(R2@rot(t)@rel0-RP_)); RL2=R2@rot(b_*.62); R2=R2@rot(b_*.22)
    q=W[idx_parent(S,RARM[0])][0]; return {RARM[0]:q.T@R1,RARM[1]:np.eye(3),RARM[2]:R1.T@R2,RARM[3]:R2.T@RL2,RARM[4]:RL2.T@RP_}
def officer(files,made,root):
    n='v_pistol_o'
    if n in made: return n
    made.add(n); b=pistol('rga'); L=ck.parse(b); S=skel(pistol('rgm')); c=0
    for e in walk(L,b'ANIM'):
        a=nm(e); h=next(walk(e[5],b'CHRC'),None)
        if h is None or not a.startswith('ready\\') or re.search('kneel|prone|heroic|putaway|draw|offhand|gesture|signal',a): continue
        names={x[0] for x in chans(h[5])[0]}
        if 'bone:'+RARM[0] in names: h[5]=setarm(S,h[5],_chest(S,pose(S,h[5]),'fast' in a)); c+=1
    d=root+n+'/'+n+'.'; files[d+'rga']=b[:36]+ck.ser(L)
    for x in('rgo','rgm','mua','muax','sua','rpb'):
        for q in('ArtHigh','ArtArmies'):
            f='/tmp/an1/%s__art__armies__common__weapons__pistol__pistol.%s'%(q,x)
            if os.path.exists(f): files[d+x]=open(f,'rb').read(); break
    print('officer movements',c); return n
import os
